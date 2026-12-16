"""Login, password hashing and access rules.

Roles
  viewer < engineer < admin   hub staff: see the whole fleet; accepted only on the hub machine itself
  owner                       a vehicle owner: sees and decides updates for the assigned vehicle(s) only

Requests arriving from the internet pass through Caddy, which sets X-SDV-Via: public (replacing any value a
client sends). Staff accounts are refused on that path. Accounts are re-read on every request, so deleting an
owner or changing a password ends existing sessions at once.
"""
import hashlib
import time

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config
from .db import db

ROLE_RANK = {"owner": 0, "viewer": 0, "engineer": 1, "admin": 2}
STAFF = {"viewer", "engineer", "admin"}
_bearer = HTTPBearer(auto_error=False)
_EXPIRED = "Sign in again: your session is invalid or expired"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def check_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def from_internet(headers) -> bool:
    return headers.get("x-sdv-via") == "public"


def _version(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


def issue_token(email: str, role: str, password_hash: str) -> str:
    now = int(time.time())
    payload = {"sub": email, "role": role, "pv": _version(password_hash), "iat": now,
               "exp": now + config.JWT_HOURS * 3600}
    return jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


async def authenticate(token: str, public: bool) -> dict:
    """Returns {sub, role, pv} for a valid token of an existing account, else raises 401/403."""
    try:
        claims = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _EXPIRED) from exc
    row = await db.get_user(str(claims.get("sub", "")))
    if row is None or claims.get("pv") != _version(row["password_hash"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, _EXPIRED)
    if public and row["role"] != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Hub accounts work only on the hub itself")
    return {"sub": row["email"], "role": row["role"], "pv": claims["pv"]}


async def allowed_vehicles(user: dict) -> set[str] | None:
    """None means every vehicle. Anything that is not a staff role is limited to its assigned vehicles."""
    if user["role"] in STAFF:
        return None
    return await db.user_vehicles(user["sub"])


async def current_user(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> dict:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to use the fleet API")
    return await authenticate(creds.credentials, from_internet(request.headers))


def require_role(minimum: str):
    def checker(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in STAFF or ROLE_RANK[user["role"]] < ROLE_RANK[minimum]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"This action needs the {minimum} role")
        return user
    return checker
