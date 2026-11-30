"""Vector index abstraction (4.3.1). Provider: ChromaDB.
Everything ChromaDB-specific stays in this file, so 4.3.2 only talks to VectorStore."""
from pathlib import Path

import chromadb

INDEX_PATH = Path("data/index")
COLLECTION_NAME = "policy_chunks"

# Chunk fields stored as metadata next to each vector (the metadata model's chunk fields)
METADATA_FIELDS = ["source_id", "title", "document_type", "version", "effective_date",
                   "access_label", "checksum", "chunk_id", "section", "sequence"]


class VectorStore:
    def __init__(self, path=INDEX_PATH, collection_name=COLLECTION_NAME):
        self.client = chromadb.PersistentClient(path=str(path))   # saved to disk, survives restarts
        self.collection_name = collection_name
        self.collection = self._open_collection()

    def _open_collection(self):
        # cosine = compare vectors by direction (meaning), the usual choice for text embeddings
        return self.client.get_or_create_collection(
            name=self.collection_name, metadata={"hnsw:space": "cosine"})

    def reset(self):
        """Delete everything, for a full rebuild"""
        self.client.delete_collection(self.collection_name)
        self.collection = self._open_collection()

    def upsert(self, chunks, vectors):
        """Store chunks with their vectors. Upsert = insert new IDs, overwrite existing ones,
        so re-running or retrying never creates duplicates."""
        self.collection.upsert(
            ids=[chunk["evidence_ref"] for chunk in chunks],          # e.g. "KB-001#c004", unique per chunk
            embeddings=vectors,
            documents=[chunk["text"] for chunk in chunks],
            metadatas=[{field: chunk[field] for field in METADATA_FIELDS} for chunk in chunks],
        )

    def count(self):
        return self.collection.count()

    def get_all(self):
        """Every stored record: ids, vectors and metadata (used by validation)"""
        return self.collection.get(include=["embeddings", "metadatas"])

    def search(self, query_vector, top_k=5, where=None):
        """Find the top_k closest chunks. where = optional metadata filter,
        e.g. {"access_label": "Internal"}. Returns plain dicts, so callers never see ChromaDB"""
        result = self.collection.query(query_embeddings=[query_vector], n_results=top_k,
                                       where=where, include=["documents", "metadatas", "distances"])
        hits = []
        for ref, text, metadata, distance in zip(result["ids"][0], result["documents"][0],
                                                 result["metadatas"][0], result["distances"][0]):
            hits.append({"evidence_ref": ref, "text": text, "metadata": metadata,
                         "score": round(1 - distance, 4)})   # cosine distance -> similarity (higher = closer)
        return hits