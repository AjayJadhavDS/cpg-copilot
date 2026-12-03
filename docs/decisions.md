## ADR-001: Dataset and storage
- Data: M5 subset, last 365 days, all 10 stores; inventory is synthetic.
- Storage: BigQuery, sales_daily partitioned by date, clustered by store_id and item_id.
- Why: realistic CPG data at a size that stays inside the free tier.

## ADR-002: Model access
- Gemini via Vertex AI with Application Default Credentials, not an AI Studio API key.
- Why: IAM-controlled, no secrets in code, same auth locally and on Cloud Run.