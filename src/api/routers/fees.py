"""Fee routes. Each route only calls the service."""
from typing import Literal, Optional

from fastapi import APIRouter, Header, Request

from src.api.schemas import FeeReversalRequest, FeeReversalResult

from fastapi import Depends
from src.api.auth import get_current_user, get_staff_user

router = APIRouter(prefix="/fees", tags=["Fees"])


@router.patch("/{fee_id}/reverse", response_model=FeeReversalResult)
def reverse_fee(fee_id: str, body: FeeReversalRequest, request: Request,
                user: dict = Depends(get_staff_user)):
    return request.app.state.service.reverse_fee(
        fee_id, body.reason, role=user["role"], actor_id=user["user_id"])
