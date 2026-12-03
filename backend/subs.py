from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db import get_db
from history import created, deleted, diff, get_actor, get_history, log_change, snapshot
from models import Subscription

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])

Status = Literal["active", "cancelled"]

RESOURCE = "subscriptions"
FIELDS = ["name", "price", "currency", "type", "renewal_date", "user_id", "status"]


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
def get_subs(user_id: int | None = None, status: Status | None = None, db: Session = Depends(get_db)):
    query = select(Subscription)
    if user_id is not None:
        query = query.where(Subscription.user_id == user_id)
    if status is not None:
        query = query.where(Subscription.status == status)
    query = query.order_by(Subscription.renewal_date, Subscription.id)

    subs = db.scalars(query).all()
    return {"items": [SubOut.model_validate(sub) for sub in subs]}


@router.get("/{sub_id}/history")
def get_sub_history(sub_id: int, db: Session = Depends(get_db)):
    return get_history(db, RESOURCE, sub_id, record_exists=db.get(Subscription, sub_id) is not None)


@router.get("/{sub_id}")
def get_sub(sub_id: int, db: Session = Depends(get_db)):
    return {"items": SubOut.model_validate(_get_sub_or_404(db, sub_id))}


@router.post("")
def create_sub(sub: SubCreate, db: Session = Depends(get_db), actor: int | None = Depends(get_actor)):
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


def _update_sub(sub_id: int, fields: dict, db: Session, actor: int | None, method_action: str):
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

    return {"items": SubOut.model_validate(sub)}

def _delete_sub(sub_id: int, db: Session, actor: int | None):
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
    return {"items": out}

@router.put("/{sub_id}")
def replace_sub(sub_id: int, sub: SubUpdate, db: Session = Depends(get_db), actor: int | None = Depends(get_actor)):
    return _update_sub(sub_id, sub.model_dump(), db, actor, "update")


@router.patch("/{sub_id}")
def update_sub(sub_id: int, sub: SubPatch, db: Session = Depends(get_db), actor: int | None = Depends(get_actor)):
    return _update_sub(sub_id, sub.model_dump(exclude_unset=True, exclude_none=True), db, actor, "patch")

@router.delete("/{sub_id}")
def delete_sub(sub_id: int, db: Session = Depends(get_db), actor: int | None = Depends(get_actor)):
    return _delete_sub(sub_id, db, actor)
