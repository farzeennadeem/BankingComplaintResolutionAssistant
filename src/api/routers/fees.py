"""Fee routes. Each route only calls the service."""
from typing import Literal, Optional

from fastapi import APIRouter, Header, Request

from src.api.schemas import FeeReversalRequest, FeeReversalResult

router = APIRouter(prefix="/fees", tags=["Fees"])


@router.patch("/{fee_id}/reverse", response_model=FeeReversalResult)
def reverse_fee(fee_id: str, body: FeeReversalRequest, request: Request,
                x_actor_role: Literal["Analyst", "Supervisor"] = Header(),
                x_actor_id: Optional[str] = Header(default=None)):
    return request.app.state.service.reverse_fee(
        fee_id, body.reason, role=x_actor_role, actor_id=x_actor_id)
