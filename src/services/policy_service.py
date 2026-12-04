"""Policy service: policy search rules in one place, used by the API router and the MCP tool."""
from datetime import date

from src.domain.errors import DependencyUnavailable, ValidationError
from src.rag.retrieval import RetrievalService, RetrievalUnavailableError

# A result at or above this score counts as relevant evidence (spec BR-RAG-02).
RELEVANCE_THRESHOLD = 0.6

# Which documents each role may see (spec 6.3). None = no access filter
ROLE_ACCESS = {"Analyst": "Internal", "Supervisor": None}


class PolicyService:
    def __init__(self, retrieval=None):
        self.retrieval = retrieval  # created on first search if not given

    def _get_retrieval(self):
        """Create RetrievalService lazily, so the app still starts if the index isn't set up."""
        if self.retrieval is None:
            self.retrieval = RetrievalService()
        return self.retrieval

    def search(self, query, role, top_k=5, document_type=None, source_ids=None, effective_on=None):
        if not query.strip():
            raise ValidationError("query must not be blank")

        try:
            results = self._get_retrieval().retrieve(
                query, top_k=top_k,
                document_type=document_type,
                source_id=source_ids,
                access_label=ROLE_ACCESS[role])  # role decides which documents are visible
        except (RetrievalUnavailableError, ValueError):  # index down, or Gemini failed
            raise DependencyUnavailable("Policy search is temporarily unavailable.")

        # Only versions in force on the date (default today)
        effective_on = (effective_on or date.today()).isoformat()
        results = [r for r in results if r["metadata"]["effective_date"] <= effective_on]

        # Flatten into the contract's PolicyEvidence shape
        evidence = [{**r["metadata"], "evidence_ref": r["evidence_ref"], "text": r["text"],
                     "score": max(0.0, r["score"])} for r in results]

        sufficient = any(e["score"] >= RELEVANCE_THRESHOLD for e in evidence)
        return {"query": query,
                "evidence_status": "sufficient" if sufficient else "insufficient_evidence",
                "results": evidence,
                "conflicts": []}