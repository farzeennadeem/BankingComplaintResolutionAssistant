# Retrieval Service Contract

Module: `src/rag/retrieval.py`
Used by: Exercise 4.4.1 (grounded answers). Callers use `RetrievalService` only, never ChromaDB directly.

## Call

```python
from src.rag.retrieval import RetrievalService

service = RetrievalService()
results = service.retrieve(
    query="How should a disputed fee be investigated?",
    top_k=5,
    document_type=None,
    version=None,
    access_label=None,
    rerank_results=False,
)
```

## Input

| Field | Type | Required | Default | Rules |
|---|---|---|---|---|
| `query` | string | Yes | — | Must not be empty or only spaces |
| `top_k` | int | No | 5 | Number of results to return |
| `document_type` | string | No | None | Policy, Playbook, Guide, FAQ, Casebook or Bulletin |
| `version` | string | No | None | e.g. "2.1" |
| `access_label` | string | No | None | Internal or Restricted |
| `rerank_results` | bool | No | False | True adds `rerank_score` and re-sorts by it |

Filters use the field names from the metadata model (4.1.2) and are applied before ranking, so a filtered-out chunk is never returned.

## Output

A list of up to `top_k` results, best first. Empty list if nothing matches.

| Field | Type | Meaning |
|---|---|---|
| `evidence_ref` | string | Citable chunk ID: `source_id#chunk_id`, e.g. `KB-003#c004` |
| `text` | string | The chunk text, starting with its section heading |
| `score` | float | Vector similarity, 0 to 1 (higher = closer in meaning). Always present, never changed by reranking |
| `rerank_score` | int | Number of words shared with the query. Only present when `rerank_results=True` |
| `metadata` | object | `source_id`, `title`, `document_type`, `version`, `effective_date`, `access_label`, `checksum`, `chunk_id`, `section`, `sequence` |

Example (from `retrieval_sample_results.json`, RET-002):

```json
{
  "evidence_ref": "KB-003#c004",
  "text": "3. Investigation Sequence\n• Validate identity before customer-specific retrieval. ...",
  "score": 0.8129,
  "rerank_score": 1,
  "metadata": {
    "source_id": "KB-003",
    "title": "Fee, Charge and Interest Complaint Playbook",
    "document_type": "Playbook",
    "version": "2.0",
    "effective_date": "2026-03-01",
    "access_label": "Internal",
    "checksum": "sha256:09198c23...",
    "chunk_id": "c004",
    "section": "3. Investigation Sequence",
    "sequence": 4
  }
}
```

## Errors

| Situation | Behaviour |
|---|---|
| Empty or blank query | Raises `ValueError("Query cannot be empty")`, before any API call |
| No matching chunks | Returns `[]` (not an error) |
| Vector store unavailable | Raises `RetrievalUnavailableError("Retrieval service unavailable")` |

## Notes for callers

- Use `evidence_ref`, `title`, `version` and `section` to build citations.
- An empty result list means there is no evidence: the caller should abstain, not guess.
- Access control is the caller's job: pass `access_label="Internal"` for Analysts.
- Reranking is optional and simple (shared-word count), so it may not change the order.