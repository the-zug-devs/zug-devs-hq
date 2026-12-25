"""API-key auth for write endpoints.

Writes fail closed: if ZUG_API_KEY is unset in the environment, every
POST is refused. The key itself lives only in the deployment
environment (Databricks app secret/env) and in the caller's secret
store — never in this repo.
"""

import os
import secrets

from fastapi import Header, HTTPException


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.environ.get("ZUG_API_KEY")
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Writes disabled: ZUG_API_KEY is not configured.",
        )
    if x_api_key is None or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")
