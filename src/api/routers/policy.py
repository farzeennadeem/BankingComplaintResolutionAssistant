"""Policy routes (Sprint 2). POST /policy/query wraps the 4.3.2 retrieval service,
so policy search runs through the API instead of the command line.
Route -> RetrievalService -> VectorStore (ChromaDB) + Gemini."""
from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Header, Request

from src.api.schemas import PolicyQueryRequest, PolicyQueryResponse
from src.domain.errors import DependencyUnavailable, ValidationError
from src.rag.retrieval import RetrievalService, RetrievalUnavailableError

router = APIRouter(prefix="/policy", tags=["Policy"])

# A result at or above this score counts as relevant evidence (spec BR-RAG-02).
# Assumed value: good matches in our tests scored about 0.8. Agree the final value with the coach.
RELEVANCE_THRESHOLD = 0.6

# Which documents each role may see (spec 6.3). None = no access filter (Internal and Restricted)
ROLE_ACCESS = {"Analyst": "Internal", "Supervisor": None}


def get_retrieval(request):
    """Create the RetrievalService on the first search, then reuse it.
    Created lazily so the rest of the API still starts if .env or the index isn't set up."""
    if request.app.state.retrieval is None:
        request.app.state.retrieval = RetrievalService()
    return request.app.state.retrieval


@router.post("/query", response_model=PolicyQueryResponse)
def search_policy(body: PolicyQueryRequest, request: Request,
                  x_actor_role: Literal["Analyst", "Supervisor"] = Header(),
                  x_actor_id: Optional[str] = Header(default=None)):
    if not body.query.strip():
        raise ValidationError("query must not be blank")

    filters = body.filters
    try:
        results = get_retrieval(request).retrieve(
            body.query, top_k=body.top_k,
            document_type=filters.document_type,
            source_id=filters.source_ids,
            access_label=ROLE_ACCESS[x_actor_role])
    except (RetrievalUnavailableError, ValueError):     # index down, or Gemini failed after its retries
        raise DependencyUnavailable("Policy search is temporarily unavailable.")

    # Only versions in force on the requested date (default today). ISO dates compare correctly as text
    effective_on = (filters.effective_on or date.today()).isoformat()
    results = [r for r in results if r["metadata"]["effective_date"] <= effective_on]

    # Flatten each result into the contract's PolicyEvidence shape
    evidence = [{**r["metadata"], "evidence_ref": r["evidence_ref"], "text": r["text"],
                 "score": max(0.0, r["score"])} for r in results]

    sufficient = any(e["score"] >= RELEVANCE_THRESHOLD for e in evidence)
    return {"query": body.query,
            "evidence_status": "sufficient" if sufficient else "insufficient_evidence",
            "results": evidence,
            "conflicts": []}
