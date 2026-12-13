from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from redis import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from cache import cache_delete, cache_delete_prefix, cached, get_redis
from db import get_db
from events import send_task
from history import created, deleted, diff, get_actor, get_history, log_change, snapshot
from models import Subscription, User

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])

Status = Literal["active", "cancelled"]

RESOURCE = "subscriptions"
FIELDS = ["name", "price", "currency", "type", "renewal_date", "user_id", "status"]

LIST_PREFIX = "subs:list:"


def _list_key(user_id: int | None, status: str | None) -> str:
    return f"{LIST_PREFIX}user={user_id if user_id is not None else 'all'}:status={status or 'all'}"


def _item_key(sub_id: int) -> str:
    return f"subs:item:{sub_id}"


def _queue_mail(db: Session, kind: str, sub: dict):
    user = db.get(User, sub["user_id"])
    send_task({"kind": kind, "to": user.email, "user_name": user.name, "subscription": sub})


def _invalidate(r: Redis, sub_id: int | None = None):
    cache_delete_prefix(r, LIST_PREFIX)
    if sub_id is not None:
        cache_delete(r, _item_key(sub_id))


class SubCreate(BaseModel):
    name: str = Field(min_length=1)
    price: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    type: str = Field(min_length=1)
    renewal_date: date
    user_id: int
    status: Status = "active"

class SubUpdate(BaseModel):
    name: str = Field(min_length=1)
    price: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    type: str = Field(min_length=1)
    renewal_date: date
    user_id: int
    status: Status


class SubPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    price: Decimal | None = Field(default=None, gt=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    type: str | None = Field(default=None, min_length=1)
    renewal_date: date | None = None
    user_id: int | None = None
    status: Status | None = None


class SubOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: float
    currency: str
    type: str
    renewal_date: date
    user_id: int
    status: str
    created_at: datetime


@router.get("")
def get_subs(user_id: int | None = None, status: Status | None = None, db: Session = Depends(get_db),
             r: Redis = Depends(get_redis)):
    def load():
        query = select(Subscription)
        if user_id is not None:
            query = query.where(Subscription.user_id == user_id)
        if status is not None:
            query = query.where(Subscription.status == status)
        query = query.order_by(Subscription.renewal_date, Subscription.id)

        subs = db.scalars(query).all()
        return {"items": [SubOut.model_validate(sub).model_dump(mode="json") for sub in subs]}

    return cached(r, _list_key(user_id, status), load)


@router.get("/{sub_id}/history")
def get_sub_history(sub_id: int, db: Session = Depends(get_db)):
    return get_history(db, RESOURCE, sub_id, record_exists=db.get(Subscription, sub_id) is not None)


@router.get("/{sub_id}")
def get_sub(sub_id: int, db: Session = Depends(get_db), r: Redis = Depends(get_redis)):
    def load():
        return {"items": SubOut.model_validate(_get_sub_or_404(db, sub_id)).model_dump(mode="json")}

    return cached(r, _item_key(sub_id), load)


@router.post("")
def create_sub(sub: SubCreate, db: Session = Depends(get_db), actor: int | None = Depends(get_actor),
               r: Redis = Depends(get_redis)):
    data = sub.model_dump()
    new_sub = Subscription(**data)
    db.add(new_sub)
    try:
        db.flush()
        log_change(db, RESOURCE, new_sub.id, "create", created(data), actor)
        db.commit()
    except IntegrityError as e:
        db.rollback()
        print(f"Error creating subscription: {e.orig}")
        raise HTTPException(status_code=400, detail="Nieznany typ subskrypcji albo użytkownik")

    _invalidate(r)
    _queue_mail(db, "subscription_created", SubOut.model_validate(new_sub).model_dump(mode="json"))
    return {"ok": True, "id": new_sub.id}

def _get_sub_or_404(db: Session, sub_id: int) -> Subscription:
    sub = db.get(Subscription, sub_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Nie ma takiej subskrypcji")
    return sub


def _action_for(method_action: str, changes: dict) -> str:
    if set(changes) == {"status"}:
        return "cancel" if changes["status"]["new"] == "cancelled" else "restore"
    return method_action


def _update_sub(sub_id: int, fields: dict, db: Session, actor: int | None, method_action: str, r: Redis):
    if not fields:
        raise HTTPException(status_code=400, detail="Brak pól do aktualizacji")

    sub = _get_sub_or_404(db, sub_id)
    changes = diff(snapshot(sub, list(fields)), fields)
    for field, value in fields.items():
        setattr(sub, field, value)

    log_change(db, RESOURCE, sub_id, _action_for(method_action, changes), changes, actor)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        print(f"Error updating subscription: {e.orig}")
        raise HTTPException(status_code=400, detail="Nieznany typ subskrypcji albo użytkownik")

    _invalidate(r, sub_id)
    return {"items": SubOut.model_validate(sub)}

def _delete_sub(sub_id: int, db: Session, actor: int | None, r: Redis):
    sub = _get_sub_or_404(db, sub_id)
    out = SubOut.model_validate(sub)

    try:
        log_change(db, RESOURCE, sub_id, "delete", deleted(snapshot(sub, FIELDS)), actor)
        db.delete(sub)
        db.commit()
    except IntegrityError as e:
        db.rollback()
        print(f"Error deleting subscription: {e.orig}")
        raise HTTPException(status_code=400, detail="Nie można usunąć subskrypcji")

    _invalidate(r, sub_id)
    _queue_mail(db, "subscription_deleted", out.model_dump(mode="json"))
    return {"items": out}

@router.put("/{sub_id}")
def replace_sub(sub_id: int, sub: SubUpdate, db: Session = Depends(get_db), actor: int | None = Depends(get_actor),
                r: Redis = Depends(get_redis)):
    return _update_sub(sub_id, sub.model_dump(), db, actor, "update", r)


@router.patch("/{sub_id}")
def update_sub(sub_id: int, sub: SubPatch, db: Session = Depends(get_db), actor: int | None = Depends(get_actor),
               r: Redis = Depends(get_redis)):
    return _update_sub(sub_id, sub.model_dump(exclude_unset=True, exclude_none=True), db, actor, "patch", r)

@router.delete("/{sub_id}")
def delete_sub(sub_id: int, db: Session = Depends(get_db), actor: int | None = Depends(get_actor),
               r: Redis = Depends(get_redis)):
    return _delete_sub(sub_id, db, actor, r)
