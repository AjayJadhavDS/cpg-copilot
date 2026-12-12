import os
from pathlib import Path

import chromadb
from google import genai
from google.genai.types import EmbedContentConfig

DB_PATH = Path(__file__).resolve().parents[2] / "rag_ingest" / "chroma_db"
_collection = chromadb.PersistentClient(path=str(DB_PATH)).get_collection("policies")
_client = None


def _embed_query(text: str) -> list[float]:
    global _client
    if _client is None:   # create on first use, after .env is loaded
        _client = genai.Client(vertexai=True,
                               project=os.getenv("GOOGLE_CLOUD_PROJECT"),
                               location="us-central1")
    resp = _client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=EmbedContentConfig(task_type="RETRIEVAL_QUERY", output_dimensionality=768),
    )
    return resp.embeddings[0].values


def search_policies(query: str) -> dict:
    """Search FreshMart's policy documents: distributor discounts, returns,
    replenishment SOP (reorder rules, order quantity, case sizes, lead times)
    and the business glossary (revenue, last month/quarter, velocity, regions).
    Returns the 3 most relevant sections with their source."""
    res = _collection.query(query_embeddings=[_embed_query(query)], n_results=3)
    return {"results": [
        {"source": f"{m['doc']} > {m['section']}", "text": d, "distance": round(dist, 3)}
        for d, m, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
    ]}