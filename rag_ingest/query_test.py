import chromadb
from ingest import embed, DB_PATH

col = chromadb.PersistentClient(path=str(DB_PATH)).get_collection("policies")
q = "How much discount does a distributor get for a 3 lakh order?"
res = col.query(query_embeddings=[embed(q, "RETRIEVAL_QUERY")], n_results=3)
for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
    print(f"{dist:.3f}  {meta['doc']} -> {meta['section']}")