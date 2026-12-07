"""Account routes. Each route only calls the service."""
from typing import Literal, Optional

from fastapi import APIRouter, Header, Query, Request

from src.api.schemas import (AccountBalance, AccountTransactions, BalanceUpdateRequest,
                             BalanceUpdateResult)

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("/{account_id}/balance", response_model=AccountBalance)
def get_account_balance(account_id: str, request: Request):
    return request.app.state.service.get_account_balance(account_id)


@router.get("/{account_id}/transactions", response_model=AccountTransactions)
def get_transactions(account_id: str, request: Request,
                     limit: int = Query(default=20, ge=1, le=100)):
    return request.app.state.service.get_transactions(account_id, limit)


@router.patch("/{account_id}/balance", response_model=BalanceUpdateResult)
def update_balance(account_id: str, body: BalanceUpdateRequest, request: Request,
                   x_actor_role: Literal["Analyst", "Supervisor"] = Header(),
                   x_actor_id: Optional[str] = Header(default=None)):
    return request.app.state.service.update_balance(
        account_id, body.amount, body.reason, role=x_actor_role, actor_id=x_actor_id)
