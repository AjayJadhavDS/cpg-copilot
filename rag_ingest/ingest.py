import os
from pathlib import Path

import chromadb
from google import genai
from google.genai.types import EmbedContentConfig

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "groovy-facet-516516-v8")
BASE = Path(__file__).resolve().parent          # the rag_ingest folder
DOCS = BASE.parent / "data" / "policies"
DB_PATH = BASE / "chroma_db"

client = genai.Client(vertexai=True, project=PROJECT, location="us-central1")


def embed(text: str, task_type: str) -> list[float]:
    resp = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=EmbedContentConfig(task_type=task_type, output_dimensionality=768),
    )
    return resp.embeddings[0].values


def chunk_markdown(path: Path) -> list[dict]:
    """One chunk per '## ' section, keeping the doc title for context."""
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ").strip()
    chunks, section, body = [], None, []
    for line in lines[1:] + ["## END"]:
        if line.startswith("## "):
            if section and body:
                text = f"{title} - {section}\n" + "\n".join(body).strip()
                chunks.append({"doc": path.name, "section": section, "text": text})
            section, body = line[3:].strip(), []
        else:
            body.append(line)
    return chunks


def main():
    db = chromadb.PersistentClient(path=str(DB_PATH))
    col = db.get_or_create_collection("policies", metadata={"hnsw:space": "cosine"})

    chunks = [c for f in sorted(DOCS.glob("*.md")) for c in chunk_markdown(f)]
    for i, c in enumerate(chunks):
        col.upsert(
            ids=[f"{c['doc']}::{c['section']}"],
            embeddings=[embed(c["text"], "RETRIEVAL_DOCUMENT")],
            documents=[c["text"]],
            metadatas=[{"doc": c["doc"], "section": c["section"]}],
        )
        print(f"[{i + 1}/{len(chunks)}] {c['doc']} -> {c['section']}")
    print("Total chunks in collection:", col.count())


if __name__ == "__main__":
    main()