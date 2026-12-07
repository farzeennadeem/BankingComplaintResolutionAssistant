"""Complaint routes (Exercise 3.2.2). Each route only calls the service;
the service decides what is allowed."""
from typing import Literal, Optional

from decimal import Decimal

from fastapi import APIRouter, Header, Query, Request

from src.api.schemas import (AssignRequest, AssignResult, CloseRequest, CloseResult, Complaint,
                             ComplaintUpdateRequest, ComplaintUpdateResult, CreateComplaintRequest,
                             CreateComplaintResult, DeleteResult, StatusUpdateRequest,
                             StatusUpdateResult)

Role = Literal["Analyst", "Supervisor"]

router = APIRouter(prefix="/complaints", tags=["Complaints"])


@router.get("/{complaint_id}", response_model=Complaint)
def get_complaint(complaint_id: str, request: Request):
    return request.app.state.service.get_complaint(complaint_id)


@router.post("", response_model=CreateComplaintResult, status_code=201)
def create_complaint(body: CreateComplaintRequest, request: Request,
                     x_actor_id: Optional[str] = Header(default=None)):
    return request.app.state.service.create_complaint(
        body.customer_id, body.account_id, body.channel, body.category,
        body.complaint_text, body.priority, actor_id=x_actor_id)


@router.patch("/{complaint_id}/status", response_model=StatusUpdateResult)
def change_status(complaint_id: str, body: StatusUpdateRequest, request: Request,
                  x_actor_role: Literal["Analyst", "Supervisor"] = Header(),
                  x_actor_id: Optional[str] = Header(default=None)):
    return request.app.state.service.change_status(
        complaint_id, body.target_status, body.reason, role=x_actor_role, actor_id=x_actor_id)


@router.put("/{complaint_id}", response_model=ComplaintUpdateResult)
def update_complaint(complaint_id: str, body: ComplaintUpdateRequest, request: Request,
                     x_actor_role: Role = Header(),
                     x_actor_id: Optional[str] = Header(default=None)):
    return request.app.state.service.update_complaint(
        complaint_id, body.category, body.priority, body.complaint_text,
        role=x_actor_role, actor_id=x_actor_id)


@router.patch("/{complaint_id}/assignee", response_model=AssignResult)
def assign_complaint(complaint_id: str, body: AssignRequest, request: Request,
                     x_actor_role: Role = Header(),
                     x_actor_id: Optional[str] = Header(default=None)):
    return request.app.state.service.assign_complaint(
        complaint_id, body.analyst_id, role=x_actor_role, actor_id=x_actor_id)


@router.post("/{complaint_id}/close", response_model=CloseResult)
def close_complaint(complaint_id: str, body: CloseRequest, request: Request,
                    x_actor_role: Role = Header(),
                    x_actor_id: Optional[str] = Header(default=None)):
    return request.app.state.service.close(
        complaint_id, Decimal(str(body.compensation_cad)), role=x_actor_role, actor_id=x_actor_id)


@router.delete("/{complaint_id}", response_model=DeleteResult)
def delete_complaint(complaint_id: str, request: Request,
                     reason: str = Query(min_length=5, max_length=500),   # DELETE has no body, so reason is a query parameter
                     x_actor_role: Role = Header(),
                     x_actor_id: Optional[str] = Header(default=None)):
    return request.app.state.service.delete_complaint(
        complaint_id, reason, role=x_actor_role, actor_id=x_actor_id)
