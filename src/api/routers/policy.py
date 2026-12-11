"""Policy routes. The route only calls PolicyService; the service holds the rules."""
from typing import Literal, Optional

from fastapi import APIRouter, Header, Request

from src.api.schemas import PolicyQueryRequest, PolicyQueryResponse
from src.rag.retrieval import RetrievalService
from src.services.policy_service import PolicyService

from fastapi import Depends
from src.api.auth import get_current_user, get_staff_user

router = APIRouter(prefix="/policy", tags=["Policy"])


def get_retrieval(request):
    """Create the RetrievalService on the first search, then reuse it."""
    if request.app.state.retrieval is None:
        request.app.state.retrieval = RetrievalService()
    return request.app.state.retrieval


@router.post("/query", response_model=PolicyQueryResponse)
def search_policy(body: PolicyQueryRequest, request: Request,
                  user: dict = Depends(get_staff_user)):
    service = PolicyService(get_retrieval(request))
    return service.search(body.query, user["role"], top_k=body.top_k,
                          document_type=body.filters.document_type,
                          source_ids=body.filters.source_ids,
                          effective_on=body.filters.effective_on)