from datetime import datetime

import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from redis import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from cache import cache_delete, cached, get_redis
from db import get_db
from history import HIDDEN, created, diff, get_actor, get_history, log_change, snapshot
from models import User

RESOURCE = "users"
LIST_KEY = "users:list"


def _item_key(id: int) -> str:
    return f"users:item:{id}"


EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=8, max_length=128)

class UserUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=8, max_length=128)

class UserPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, pattern=EMAIL_PATTERN, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)

class UserLogin(BaseModel):
    email: str
    password: str

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    created_at: datetime


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def check_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


router = APIRouter(prefix="/users", tags=["users"])

@router.get("")
def get_users(db: Session = Depends(get_db), r: Redis = Depends(get_redis)):
    def load():
        users = db.scalars(select(User).order_by(User.id)).all()
        return {"items": [UserOut.model_validate(user).model_dump(mode="json") for user in users]}

    return cached(r, LIST_KEY, load)

@router.get("/{id}/history")
def get_user_history(id: int, db: Session = Depends(get_db)):
    return get_history(db, RESOURCE, id, record_exists=db.get(User, id) is not None)

@router.get("/{id}")
def get_user(id: int, db: Session = Depends(get_db), r: Redis = Depends(get_redis)):
    def load():
        return {"items": UserOut.model_validate(_get_user_or_404(db, id)).model_dump(mode="json")}

    return cached(r, _item_key(id), load)

@router.post("")
def create_user(user: UserCreate, db: Session = Depends(get_db), actor: int | None = Depends(get_actor),
                r: Redis = Depends(get_redis)):
    data = user.model_dump()
    data["password"] = hash_password(data["password"])
    new_user = User(**data)
    db.add(new_user)
    try:
        db.flush()
        log_change(db, RESOURCE, new_user.id, "create",
                   created({**data, "password": HIDDEN}), actor or new_user.id)
        db.commit()
    except IntegrityError as e:
        db.rollback()
        print(f"Error creating user: {e.orig}")
        raise HTTPException(status_code=400, detail="Uzytkownik z takim emailem juz istnieje")

    cache_delete(r, LIST_KEY)
    return {"ok": True, "id": new_user.id}


@router.post("/login")
def login(data: UserLogin, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    
    if user is None or not check_password(data.password, user.password):
        raise HTTPException(status_code=401, detail="Zly email albo haslo")
    return {"ok": True, "user": UserOut.model_validate(user)}


def _get_user_or_404(db: Session, id: int) -> User:
    user = db.get(User, id)
    if user is None:
        raise HTTPException(status_code=404, detail="Nie ma takiego uzytkownika")
    return user


def _update_user(id: int, fields: dict, db: Session, actor: int | None, action: str, r: Redis):
    if not fields:
        raise HTTPException(status_code=400, detail="Brak pol do aktualizacji")

    user = _get_user_or_404(db, id)

    changes = diff(snapshot(user, [f for f in fields if f != "password"]),
                   {f: v for f, v in fields.items() if f != "password"})
    if "password" in fields:
        if not check_password(fields["password"], user.password):
            changes["password"] = {"old": HIDDEN, "new": HIDDEN}
        fields["password"] = hash_password(fields["password"])

    for field, value in fields.items():
        setattr(user, field, value)

    log_change(db, RESOURCE, id, action, changes, actor)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        print(f"Error updating user: {e.orig}")
        raise HTTPException(status_code=400, detail="Uzytkownik z takim emailem lub nazwa juz istnieje")

    cache_delete(r, LIST_KEY, _item_key(id))
    return {"items": UserOut.model_validate(user)}


@router.put("/{id}")
def replace_user(id: int, user: UserUpdate, db: Session = Depends(get_db), actor: int | None = Depends(get_actor),
                 r: Redis = Depends(get_redis)):
    return _update_user(id, user.model_dump(), db, actor, "update", r)


@router.patch("/{id}")
def update_user(id: int, user: UserPatch, db: Session = Depends(get_db), actor: int | None = Depends(get_actor),
                r: Redis = Depends(get_redis)):
    return _update_user(id, user.model_dump(exclude_unset=True, exclude_none=True), db, actor, "patch", r)
