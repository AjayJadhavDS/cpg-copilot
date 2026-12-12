## ADR-001 (revised): Dataset
- Replaced M5 (11M rows, cryptic IDs, 2016) with synthetic "FreshMart Foods":
  8 products, 5 Maharashtra stores, 90 days ending yesterday, 3 planted stock issues.
- Why: human-readable, verifiable by eye, known answers for evals.

## ADR-002: Model access
- Gemini via Vertex AI with Application Default Credentials, not an AI Studio API key.
- Why: IAM-controlled, no secrets in code, same auth locally and on Cloud Run.

## ADR-003: Inventory logic as an MCP server
- Stock cover and forecast computed in code (FastMCP), not by the LLM.
- Exposed via MCP so any agent/client reuses one definition; deploys separately.
- Trade-off: extra network hop and one more service to run.

## ADR-004: RAG for policy documents
- Markdown policies chunked by section, embedded with gemini-embedding-001,
  stored in local Chroma; exposed to the agent as a function tool (not MCP yet).
- Answers must cite (document > section); refuse if not found.

## ADR-005: Reorder logic in code, not in the prompt
- suggest_reorder (MCP) applies the SOP deterministically; RAG only cites it.
- Known risk: rules exist in both the SOP doc and server.py and can drift.
  Future fix: single source of truth (rules table in BigQuery).