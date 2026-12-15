"""Complaint routes (Exercise 3.2.2). Each route only calls the service;
the service decides what is allowed."""
from decimal import Decimal

from fastapi import APIRouter, Query, Request

from src.api.schemas import (AssignRequest, AssignResult, CloseRequest, CloseResult, Complaint,
                             ComplaintNotes, ComplaintQueue, ComplaintUpdateRequest,
                             ComplaintUpdateResult, CreateComplaintRequest, CreateComplaintResult,
                             DeleteResult, Note, NoteRequest, StatusUpdateRequest,
                             StatusUpdateResult, Timeline)

from fastapi import Depends
from src.api.auth import get_current_user, get_staff_user

router = APIRouter(prefix="/complaints", tags=["Complaints"])


@router.get("/queue", response_model=ComplaintQueue)          # must come before /{complaint_id}
def get_queue(request: Request, user: dict = Depends(get_staff_user)):
    """Work queue: an Analyst's assigned complaints; a Supervisor sees all open work."""
    return request.app.state.service.get_queue(user)


@router.get("/{complaint_id}/notes", response_model=ComplaintNotes)
def get_notes(complaint_id: str, request: Request, user: dict = Depends(get_staff_user)):
    return request.app.state.service.get_notes(complaint_id)


@router.post("/{complaint_id}/notes", response_model=Note, status_code=201)
def add_note(complaint_id: str, body: NoteRequest, request: Request,
             user: dict = Depends(get_staff_user)):
    """Add a note (Analyst or Supervisor). Notes can't be edited or deleted."""
    return request.app.state.service.add_note(complaint_id, body.note_text, author_id=user["user_id"])


@router.get("/{complaint_id}/timeline", response_model=Timeline)
def get_timeline(complaint_id: str, request: Request, user: dict = Depends(get_staff_user)):
    """Status changes and notes together, oldest first."""
    return request.app.state.service.get_timeline(complaint_id)


@router.get("/{complaint_id}", response_model=Complaint)
def get_complaint(complaint_id: str, request: Request, user: dict = Depends(get_current_user)):
    request.app.state.service.check_access(user, complaint_id=complaint_id)   # customers: own complaints only
    return request.app.state.service.get_complaint(complaint_id)


@router.post("", response_model=CreateComplaintResult, status_code=201)
def create_complaint(body: CreateComplaintRequest, request: Request,
                     user: dict = Depends(get_current_user)):      # customers can create too
    request.app.state.service.check_access(user, customer_id=body.customer_id)   # ...but only for themselves
    return request.app.state.service.create_complaint(
        body.customer_id, body.account_id, body.channel, body.category,
        body.complaint_text, body.priority, actor_id=user["user_id"])


@router.patch("/{complaint_id}/status", response_model=StatusUpdateResult)
def change_status(complaint_id: str, body: StatusUpdateRequest, request: Request,
                  user: dict = Depends(get_staff_user)):
    return request.app.state.service.change_status(
        complaint_id, body.target_status, body.reason, role=user["role"], actor_id=user["user_id"])


@router.put("/{complaint_id}", response_model=ComplaintUpdateResult)
def update_complaint(complaint_id: str, body: ComplaintUpdateRequest, request: Request,
                     user: dict = Depends(get_staff_user)):
    return request.app.state.service.update_complaint(
        complaint_id, body.category, body.priority, body.complaint_text,
        role=user["role"], actor_id=user["user_id"])


@router.patch("/{complaint_id}/assignee", response_model=AssignResult)
def assign_complaint(complaint_id: str, body: AssignRequest, request: Request,
                     user: dict = Depends(get_staff_user)):
    return request.app.state.service.assign_complaint(
        complaint_id, body.analyst_id, role=user["role"], actor_id=user["user_id"])


@router.post("/{complaint_id}/close", response_model=CloseResult)
def close_complaint(complaint_id: str, body: CloseRequest, request: Request,
                    user: dict = Depends(get_staff_user)):
    return request.app.state.service.close(
        complaint_id, Decimal(str(body.compensation_cad)), role=user["role"], actor_id=user["user_id"])


@router.delete("/{complaint_id}", response_model=DeleteResult)
def delete_complaint(complaint_id: str, request: Request,
                     reason: str = Query(min_length=5, max_length=500),   # DELETE has no body, so reason is a query parameter
                     user: dict = Depends(get_staff_user)):
    return request.app.state.service.delete_complaint(
        complaint_id, reason, role=user["role"], actor_id=user["user_id"])
