"""Policy routes. The route only calls PolicyService; the service holds the rules."""
from typing import Literal, Optional

from fastapi import APIRouter, Header, Request

from src.api.schemas import PolicyQueryRequest, PolicyQueryResponse
from src.rag.retrieval import RetrievalService
from src.services.policy_service import PolicyService

router = APIRouter(prefix="/policy", tags=["Policy"])


def get_retrieval(request):
    """Create the RetrievalService on the first search, then reuse it."""
    if request.app.state.retrieval is None:
        request.app.state.retrieval = RetrievalService()
    return request.app.state.retrieval


@router.post("/query", response_model=PolicyQueryResponse)
def search_policy(body: PolicyQueryRequest, request: Request,
                  x_actor_role: Literal["Analyst", "Supervisor"] = Header(),
                  x_actor_id: Optional[str] = Header(default=None)):
    service = PolicyService(get_retrieval(request))
    return service.search(body.query, x_actor_role, top_k=body.top_k,
                          document_type=body.filters.document_type,
                          source_ids=body.filters.source_ids,
                          effective_on=body.filters.effective_on)