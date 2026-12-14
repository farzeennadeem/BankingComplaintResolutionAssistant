"""Account routes. Each route only calls the service."""

from fastapi import APIRouter, Query, Request

from src.api.schemas import (AccountBalance, AccountTransactions, BalanceUpdateRequest, BalanceUpdateResult)

from fastapi import Depends
from src.api.auth import get_current_user, get_staff_user

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get("/{account_id}/balance", response_model=AccountBalance)
def get_account_balance(account_id: str, request: Request, user: dict = Depends(get_current_user)):
    request.app.state.service.check_access(user, account_id=account_id)   # customers: own accounts only
    return request.app.state.service.get_account_balance(account_id)


@router.get("/{account_id}/transactions", response_model=AccountTransactions)
def get_transactions(account_id: str, request: Request,
                     limit: int = Query(default=20, ge=1, le=100),
                     user: dict = Depends(get_current_user)):
    request.app.state.service.check_access(user, account_id=account_id)
    return request.app.state.service.get_transactions(account_id, limit)


@router.patch("/{account_id}/balance", response_model=BalanceUpdateResult)
def update_balance(account_id: str, body: BalanceUpdateRequest, request: Request,
                   user: dict = Depends(get_staff_user)):
    return request.app.state.service.update_balance(
        account_id, body.amount, body.reason, role=user["role"], actor_id=user["user_id"])
