"""Exercise 4.3.2
Turns a question into a vector with the same model used to build the index (4.3.1), then asks the VectorStore for the closest chunks."""

import json
from pathlib import Path

from src.rag.embedding_service import embed_one, load_settings, make_embedder, normalise
from src.rag.vector_store import VectorStore

DEFAULT_TOP_K = 5

TEST_SET_PATH = Path("data/raw/Test_Data/retrieval_test_set.json")
SAMPLE_RESULTS_PATH = Path("retrieval_sample_results.json")

class RetrievalUnavailableError(Exception):
    """The vector store could not be searched (e.g. the index is missing or broken)."""

def rerank(query, results):
    """Re-score results by word overlap with the question, and re-sort them"""
    query_words = set(query.lower().split())

    for r in results:           #give every result its rerank_score
        text_words = set(r["text"].lower().split())
        r["rerank_score"] = len(query_words & text_words)   # number of shared words

    return sorted(results, key=lambda r: r["rerank_score"], reverse=True)       # Sort by rerank_score, highest first


class RetrievalService:
    def __init__(self, store=None, embedder=None, settings=None):
        # Each can be passed in (e.g. a fake in tests); otherwise the real one is created
        self.settings = settings or load_settings()
        self.store = store or VectorStore()
        self.embedder = embedder or make_embedder(self.settings) 

    def _embed_query(self, query):
        """Embed the question exactly like the chunks were: same model, floats, normalised"""
        vector = [float(x) for x in embed_one(self.embedder, query)]   # numpy float32 -> plain Python floats
        return normalise(vector) if self.settings["normalise"] else vector

#Step 2 filters
    @staticmethod
    def _build_where(document_type=None, version=None, access_label=None, source_id=None):
        """Turn the filters into a ChromaDB 'where' clause, using the metadata model's field names.
        A filter can be one value ("Policy") or a list (["Policy", "FAQ"] = any of them).
        Only filters that were given are used. none given -> None (search everything)."""
        given = {"document_type": document_type, "version": version,
                 "access_label": access_label, "source_id": source_id}
        conditions = []
        for field, value in given.items():
            if value is None:
                continue
            if isinstance(value, list):
                conditions.append({field: {"$in": value}})   # any of several values
            else:
                conditions.append({field: value})

        # $and with one condition is an error so we need these cases:
        if not conditions:          # no filters: ChromaDB searches every chunk
            return None
        if len(conditions) == 1:    # one filter: use it as it is
            return conditions[0]
        # Two or more: ChromaDB needs them wrapped in "$and" (all must match)
        return {"$and": conditions}

#Step 1 retrieval + filters + rerank

    def retrieve(self, query, top_k=DEFAULT_TOP_K, document_type=None, version=None, access_label=None,
                 source_id=None, rerank_results=False):
        """Return the top_k chunks closest in meaning to the query: text, score and metadata."""
        if not query or not query.strip():                     # empty query
            raise ValueError("Query cannot be empty")

        where = self._build_where(document_type, version, access_label, source_id) #step2
        query_vector = self._embed_query(query)    # question -> vector
        
        try:
            results = self.store.search(query_vector, top_k=top_k, where=where)  # vector -> closest chunks
        except Exception as error:                             # vector store down
            raise RetrievalUnavailableError("Retrieval service unavailable") from error

        if rerank_results:
            # re-sort the same results by word overlap
            results = rerank(query, results)
        return results

def summarise(results):
    """Short, readable version of each result for retrieval_sample_results.json:
    where it came from, both scores, and the first 150 characters of the text"""
    return [{"evidence_ref": r["evidence_ref"],
             "source_id": r["metadata"]["source_id"],
             "section": r["metadata"]["section"],
             "score": r["score"],
             "rerank_score": r.get("rerank_score"),
             "text": r["text"][:150]} for r in results]

if __name__ == "__main__":
    service = RetrievalService()
    cases = json.loads(TEST_SET_PATH.read_text(encoding="utf-8"))
    report = []

    for case in cases:
        baseline = service.retrieve(case["query"], top_k=3, **case["filter"])
        reranked = service.retrieve(case["query"], top_k=3, rerank_results=True, **case["filter"])

        print(f"{case['case_id']}: {case['query']}  filter={case['filter']}")
        for label, results in (("baseline", baseline), ("reranked", reranked)):
            found = [r["metadata"]["source_id"] for r in results]
            hit = any(source in found for source in case["expected_source_ids"])
            print(f"  {label}: expected {case['expected_source_ids']} -> {'FOUND' if hit else 'NOT FOUND'}")
            for r in results:
                rr = f"  rerank {r['rerank_score']}" if "rerank_score" in r else ""
                print(f"    {r['score']:.3f}{rr}  {r['evidence_ref']:<16} {r['metadata']['section']}")
        print()

        report.append({"case_id": case["case_id"], "query": case["query"], "filter": case["filter"],
                       "expected_source_ids": case["expected_source_ids"],
                       "baseline": summarise(baseline), "reranked": summarise(reranked)})

    SAMPLE_RESULTS_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved -> {SAMPLE_RESULTS_PATH}")
    