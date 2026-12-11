"""
Authentication: hard-coded test users, signed JWT tokens, and get_current_user.
Login screens are front-end work, so test users stand in for a real login (decision D4).
"""
import os
from datetime import datetime, timedelta, timezone

import jwt                                              # PyJWT
from dotenv import load_dotenv
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.api.errors import ApiError
from src.domain.errors import ForbiddenRole

load_dotenv()

SECRET = os.getenv("JWT_SECRET")
EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
ALGORITHM = "HS256"                                     # signed with the secret: can't be changed without it

# test users: real IDs from the database
TEST_USERS = {
    "EMP001": {"user_id": "EMP001", "name": "John Smith", "role": "Analyst"},
    "EMP009": {"user_id": "EMP009", "name": "Daniel", "role": "Supervisor"},
    "CUS001": {"user_id": "CUS001", "name": "William", "role": "Customer"},
}

STAFF_ROLES = {"Analyst", "Supervisor"}

bearer = HTTPBearer(auto_error=False)                   # reads "Authorization: Bearer <token>"; adds Authorize in Swagger


def create_token(user_id: str) -> str:
    """Sign a token holding who the user is, their role and when it expires."""
    user = TEST_USERS.get(user_id)
    if user is None:
        raise ApiError(401, "UNAUTHORIZED", "Unknown user.")
    payload = {
        "sub": user["user_id"],                         # "subject": who the token is for
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(minutes=EXPIRE_MINUTES),   # expiry, checked by jwt.decode
    }
    return jwt.encode(payload, SECRET, algorithm=ALGORITHM)

def decode_token(token: str) -> dict:
    """Check the signature and expiry and return who the token belongs to.
    Raises jwt.ExpiredSignatureError / jwt.InvalidTokenError if it's no good."""
    payload = jwt.decode(token, SECRET, algorithms=[ALGORITHM])
    return {"user_id": payload["sub"], "role": payload["role"]}


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    """FastAPI dependency: the logged-in user, or 401 if the token is missing, invalid or expired."""
    if credentials is None:
        raise ApiError(401, "UNAUTHORIZED", "Missing token. Log in at POST /auth/token.")
    try:
        user = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "UNAUTHORIZED", "Token expired. Log in again.")
    except jwt.InvalidTokenError:
        raise ApiError(401, "UNAUTHORIZED", "Invalid token.")
    return {**user, "token": credentials.credentials}

def get_staff_user(user: dict = Depends(get_current_user)) -> dict:
    """Staff-only routes: the logged-in user, or 403 for a customer."""
    if user["role"] not in STAFF_ROLES:
        raise ForbiddenRole("Customers cannot use this route.")
    return user