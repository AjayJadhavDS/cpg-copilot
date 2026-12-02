## ADR-001: Dataset and storage
- Data: M5 subset, last 365 days, all 10 stores; inventory is synthetic.
- Storage: BigQuery, sales_daily partitioned by date, clustered by store_id and item_id.
- Why: realistic CPG data at a size that stays inside the free tier.