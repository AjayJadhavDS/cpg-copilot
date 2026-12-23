"""BigQuery helper shared by the MCP server and the supplier agent."""
import os
from pathlib import Path
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv(Path(__file__).parent / ".env")

PROJECT = os.environ["GOOGLE_CLOUD_PROJECT"]
DS = f"{PROJECT}.stockcheck"
_client = bigquery.Client(project=PROJECT)


def run(sql: str, **params) -> list[dict]:
    """Run a parameterised query. Params are passed as @name; type is inferred from the value."""
    qp = [bigquery.ScalarQueryParameter(k, "INT64" if isinstance(v, int) else "STRING", v)
          for k, v in params.items()]
    job = _client.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=qp))
    return [dict(r) for r in job.result()]
