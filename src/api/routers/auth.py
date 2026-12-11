"""Login routes: get a token, and check who you are."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from fastapi import Depends
from src.api.auth import get_current_user, get_staff_user

from src.api.auth import create_token, get_current_user

router = APIRouter(prefix="/auth", tags=["Auth"])


class LoginRequest(BaseModel):
    user_id: str                    # EMP001 (Analyst), EMP009 (Supervisor) or CUS001 (Customer)


@router.post("/token")
def login(body: LoginRequest):
    """Test login: returns a signed token for one of the test users."""
    return {"access_token": create_token(body.user_id), "token_type": "bearer"}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    """Who does this token belong to? Handy for testing."""
    return user