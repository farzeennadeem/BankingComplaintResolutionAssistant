"""Customer routes (Exercise 3.2.2). Each route only calls the service."""
from fastapi import APIRouter, Request

from src.api.schemas import Customer, CustomerAccounts, CustomerComplaints

from fastapi import Depends
from src.api.auth import get_current_user, get_staff_user

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("/{customer_id}", response_model=Customer)
def get_customer(customer_id: str, request: Request, user: dict = Depends(get_current_user)):
    request.app.state.service.check_access(user, customer_id=customer_id)   # customers: own record only
    return request.app.state.service.get_customer(customer_id)


@router.get("/{customer_id}/complaints", response_model=CustomerComplaints)
def get_customer_complaints(customer_id: str, request: Request, user: dict = Depends(get_current_user)):
    request.app.state.service.check_access(user, customer_id=customer_id)
    return request.app.state.service.get_customer_complaints(customer_id)


@router.get("/{customer_id}/accounts", response_model=CustomerAccounts)
def get_customer_accounts(customer_id: str, request: Request, user: dict = Depends(get_current_user)):
    request.app.state.service.check_access(user, customer_id=customer_id)
    return request.app.state.service.get_accounts(customer_id)
