"""4.3.1
"""
import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

from chromadb.utils.embedding_functions import GoogleGeminiEmbeddingFunction
from dotenv import load_dotenv

from src.rag.vector_store import METADATA_FIELDS, VectorStore

CONFIG_PATH = Path("embedding_config.json")
CHUNKS_PATH = Path("data/processed/chunks_selected.jsonl")
VALIDATION_PATH = Path("vector_index_validation.json")
NOTE_PATH = Path("embedding_operational_note.md")
MAX_RETRIES = 3
PAUSE_SECONDS = 0.8   # small gap between requests, to stay under Gemini's rate limit


# STEP 1

def load_settings():
    """Non-secret settings from embedding_config.json, key and model from .env."""
    load_dotenv()
    if not os.getenv("AI_API_KEY") or not os.getenv("EMBEDDING_MODEL"):
        sys.exit("Set AI_API_KEY and EMBEDDING_MODEL in .env")
    settings = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    settings["model"] = os.getenv("EMBEDDING_MODEL")
    return settings


# STEP 2

def make_embedder(settings):
    """Chroma's built-in Gemini function. It reads the key from AI_API_KEY itself."""
    return GoogleGeminiEmbeddingFunction(model_name=settings["model"],
                                         dimension=settings["dimensions"],
                                         api_key_env_var="AI_API_KEY")


def normalise(vector):
    """Scale a vector to length 1 (embedding_config.json "normalise": true)
    This is done so each vector's chunk has the same length and only direction matters between them
    """
    length = math.sqrt(sum(v * v for v in vector)) #pythagoras
    return [v / length for v in vector] if length else list(vector)


def embed_one(embedder, text):
    """Embed ONE text, retrying up to MAX_RETRIES times.
    gemini-embedding-2 combines a list of texts into a single embedding,
    so each text must be sent on its own."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return embedder([text])[0]
        except ValueError as error:          # the built-in function reports API errors as ValueError
            if attempt == MAX_RETRIES:
                raise
            print(f"  Attempt {attempt} failed ({error}); retrying in {2 ** attempt}s")
            time.sleep(2 ** attempt)


def embed_batch(embedder, texts, settings):
    """Embed a batch of texts, one request per text, and return one vector per text."""
    vectors = []
    for text in texts:
        vector = embed_one(embedder, text)
        vectors.append([float(x) for x in vector])   # numpy float32 -> plain Python floats for ChromaDB
        time.sleep(PAUSE_SECONDS)
    if settings["normalise"]:
        return [normalise(v) for v in vectors]
    return vectors



# STEP 3

def build_index(settings, rebuild):
    with open(CHUNKS_PATH, encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f if line.strip()]

    store = VectorStore()
    if rebuild:
        store.reset()
    embedder = make_embedder(settings)
    size = settings["batch_size"]

    print(f"Loaded {len(chunks)} chunks")
    started = time.perf_counter()
    for number, start in enumerate(range(0, len(chunks), size), start=1):
        batch = chunks[start:start + size]
        vectors = embed_batch(embedder, [c["text"] for c in batch], settings)
        store.upsert(batch, vectors)         # upsert by evidence_ref: a rerun overwrites, never duplicates
        print(f"Batch {number}: {len(batch)} chunks stored")
    duration = round(time.perf_counter() - started, 2)
    return chunks, store, duration


# STEP 4

def validate_index(chunks, store):
    records = store.get_all()
    ids, vectors, metadatas = records["ids"], records["embeddings"], records["metadatas"]
    dimensions = sorted({len(v) for v in vectors})
    missing = [ref for ref, meta in zip(ids, metadatas)
               if any(meta.get(field) in (None, "") for field in METADATA_FIELDS)]
    tests = {
        "vector_count_matches_chunks": len(ids) == len(chunks),
        "all_vectors_have_source_id": all(meta.get("source_id") for meta in metadatas),
        "rebuild_has_no_duplicates": set(ids) == {c["evidence_ref"] for c in chunks} and len(ids) == len(set(ids)),
        "dimensions_consistent": len(dimensions) == 1,
        "metadata_complete": not missing,
    }
    return {"chunk_count": len(chunks), "vector_count": len(ids),
            "dimensions": dimensions[0] if len(dimensions) == 1 else dimensions,
            "missing_metadata": len(missing), "tests": tests,
            "status": "PASS" if all(tests.values()) else "FAIL"}


# STEP 5

def write_note(settings, chunks, duration, report):
    batches = math.ceil(len(chunks) / settings["batch_size"])
    NOTE_PATH.write_text("\n".join([
        "# Embedding Operational Note",
        f"- Model: {settings['model']} ({report['dimensions']} dimensions)",
        f"- Chunks: {len(chunks)}, batch size {settings['batch_size']} ({batches} batches, "
        f"{len(chunks)} requests: gemini-embedding-2 combines a list into one embedding, so one text per request)",
        f"- Duration: {duration} s",
        f"- Usage: {sum(len(c['text']) for c in chunks)} characters sent (no token count returned)",
        f"- Validation: {report['status']}",
    ]) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true", help="clear the index first")
    args = parser.parse_args()

    settings = load_settings()
    chunks, store, duration = build_index(settings, args.rebuild)
    report = validate_index(chunks, store)
    VALIDATION_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_note(settings, chunks, duration, report)
    print(f"Validation {report['status']}: {report['vector_count']} vectors, {report['dimensions']} dimensions")


if __name__ == "__main__":
    main()