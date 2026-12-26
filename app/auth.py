"""Authentication: Entra Easy Auth for humans, API key for machines.

Decided 2026-12-25. Azure Container Apps Easy Auth (Entra ID) gates
the browser surface; /api/wealth/* is exempted at the edge so Muse
can pull and push metrics with an API key. The app therefore
authorizes wealth routes itself, accepting EITHER:

(a) the Easy Auth principal header (X-MS-CLIENT-PRINCIPAL) injected
    by ACA for an Entra-authenticated browser session, or
(b) a valid X-API-Key header matching ZUG_API_KEY (machine path,
    read + write).

Trust assumption, stated explicitly: the principal header is only
trustworthy because ACA's auth sidecar strips/overwrites it at the
edge — external callers cannot set it, and there is no
direct-to-container path on ACA external ingress. That assumption
does not hold in local dev or other deployments, so header trust is
gated behind ZUG_TRUST_EASY_AUTH_HEADERS=true, set only in the ACA
environment (Terraform). Everywhere else a spoofed header is ignored.

Writes fail closed: with no trusted principal and ZUG_API_KEY unset,
writes are refused 503 rather than silently open. The key lives only
in the deployment environment (ACA secret) and the caller's secret
store — never in this repo.
"""

import os
import secrets

from fastapi import Header, HTTPException


def _key_valid(x_api_key: str | None) -> bool:
    expected = os.environ.get("ZUG_API_KEY")
    return bool(
        expected
        and x_api_key is not None
        and secrets.compare_digest(x_api_key, expected)
    )


def _principal_trusted(x_ms_client_principal: str | None) -> bool:
    return bool(
        x_ms_client_principal
        and os.environ.get("ZUG_TRUST_EASY_AUTH_HEADERS") == "true"
    )


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Machine-write gate for modules still behind Easy Auth
    (gym/food POSTs): API key only, fail closed when unset."""
    if not os.environ.get("ZUG_API_KEY"):
        raise HTTPException(
            status_code=503,
            detail="Writes disabled: ZUG_API_KEY is not configured.",
        )
    if not _key_valid(x_api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


def require_wealth_read(
    x_api_key: str | None = Header(default=None),
    x_ms_client_principal: str | None = Header(default=None),
) -> None:
    """Wealth reads: Entra principal (browser) OR API key (Muse)."""
    if _principal_trusted(x_ms_client_principal) or _key_valid(x_api_key):
        return
    raise HTTPException(status_code=401, detail="Authentication required.")


def require_wealth_write(
    x_api_key: str | None = Header(default=None),
    x_ms_client_principal: str | None = Header(default=None),
) -> None:
    """Wealth writes: same dual auth; fail closed (503) when neither
    a trusted principal nor a configured API key exists."""
    if _principal_trusted(x_ms_client_principal) or _key_valid(x_api_key):
        return
    if not os.environ.get("ZUG_API_KEY"):
        raise HTTPException(
            status_code=503,
            detail="Writes disabled: ZUG_API_KEY is not configured.",
        )
    raise HTTPException(status_code=401, detail="Invalid or missing API key.")
