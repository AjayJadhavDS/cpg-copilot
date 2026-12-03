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