from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict, field_serializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from db import get_db
from models import History, User

HIDDEN = "***"


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource: str
    record_id: str
    action: str
    changes: dict | None
    changed_by: int | None
    changed_by_name: str | None = None
    changed_at: datetime

    @field_serializer("changed_at")
    def _utc(self, value: datetime) -> str:
        return value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def get_actor(
    x_user_id: int | None = Header(default=None),
    db: Session = Depends(get_db),
) -> int | None:
    if x_user_id is None:
        return None
    if db.get(User, x_user_id) is None:
        raise HTTPException(status_code=400, detail="Nieznany uzytkownik w naglowku X-User-Id")
    return x_user_id


def _plain(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def snapshot(obj, fields: list[str]) -> dict:
    return {field: _plain(getattr(obj, field)) for field in fields}


def diff(old: dict, new: dict) -> dict:
    changes = {}
    for field, new_value in new.items():
        old_value = old.get(field)
        if _plain(old_value) != _plain(new_value):
            changes[field] = {"old": _plain(old_value), "new": _plain(new_value)}
    return changes


def created(values: dict) -> dict:
    return {field: {"old": None, "new": _plain(value)} for field, value in values.items()}


def deleted(values: dict) -> dict:
    return {field: {"old": _plain(value), "new": None} for field, value in values.items()}


def log_change(db: Session, resource: str, record_id, action: str, changes: dict | None, actor: int | None):
    db.add(History(
        resource=resource,
        record_id=str(record_id),
        action=action,
        changes=changes,
        changed_by=actor,
        changed_at=datetime.now(timezone.utc).replace(tzinfo=None),
    ))


def get_history(db: Session, resource: str, record_id, record_exists: bool) -> dict:
    entries = db.scalars(
        select(History)
        .where(History.resource == resource, History.record_id == str(record_id))
        .order_by(History.changed_at, History.id)
    ).all()

    if not entries and not record_exists:
        raise HTTPException(status_code=404, detail="Brak historii dla tego rekordu")

    actor_ids = {e.changed_by for e in entries if e.changed_by is not None}
    names = {}
    if actor_ids:
        names = dict(db.execute(select(User.id, User.name).where(User.id.in_(actor_ids))).all())

    items = []
    for entry in entries:
        out = HistoryOut.model_validate(entry)
        out.changed_by_name = names.get(entry.changed_by)
        items.append(out)
    return {"items": items}
