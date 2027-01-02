"""Authentication: Entra Easy Auth for humans, API key for the agent.

Decided 2026-12-25. Azure Container Apps Easy Auth (Entra ID) gates
the browser surface (/api/wealth/*, principal header injected);
only /api/agent/* is exempted at the edge so Muse can pull and
push metrics with an API key. Exempt paths get NO principal header
injected -- and a caller could spoof one -- so the agent path
accepts the API key only and ignores the header entirely. The app therefore
authorizes wealth routes itself, accepting EITHER:

(a) the Easy Auth principal header (X-MS-CLIENT-PRINCIPAL) injected
    by ACA for an Entra-authenticated browser session, or
(b) a valid X-API-Key header matching ZUG_DEVS_AGENT_API_KEY — the agent
    client credential (Muse, the owner's AI agent: wealth
    events/readings writes, definitions seeding), read + write.
    Distinct from Entra human auth; the header name X-API-Key is the
    transport convention and stays generic.

Trust assumption, stated explicitly: the principal header is only
trustworthy because ACA's auth sidecar strips/overwrites it at the
edge — external callers cannot set it, and there is no
direct-to-container path on ACA external ingress. That assumption
does not hold in local dev or other deployments, so header trust is
gated behind ZUG_TRUST_EASY_AUTH_HEADERS=true, set only in the ACA
environment (Terraform). Everywhere else a spoofed header is ignored.

Identity: authenticated requests resolve to a public.app_user row
(resolve_user below). API-key requests act as the owner named by
ZUG_OWNER_ENTRA_OID; unset, they fail 503 rather than misattribute.

Writes fail closed: with no trusted principal and ZUG_DEVS_AGENT_API_KEY unset,
writes are refused 503 rather than silently open. The key lives only
in Azure Key Vault (referenced by the Container App) and the caller's secret
store — never in this repo.
"""

import base64
import binascii
import json
import os
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Header, HTTPException, Request


def _key_valid(x_api_key: str | None) -> bool:
    expected = os.environ.get("ZUG_DEVS_AGENT_API_KEY")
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
    if not os.environ.get("ZUG_DEVS_AGENT_API_KEY"):
        raise HTTPException(
            status_code=503,
            detail="Writes disabled: ZUG_DEVS_AGENT_API_KEY is not configured.",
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
    if not os.environ.get("ZUG_DEVS_AGENT_API_KEY"):
        raise HTTPException(
            status_code=503,
            detail="Writes disabled: ZUG_DEVS_AGENT_API_KEY is not configured.",
        )
    raise HTTPException(status_code=401, detail="Invalid or missing API key.")


# --- Identity resolution (app_user, 2026-12-26) -----------------------
# Authenticated requests resolve to an app_user row: Entra principal
# claims upsert by oid; the API-key (machine) path acts as the owner,
# identified by ZUG_OWNER_ENTRA_OID. If that env var is unset the
# agent path fails 503 rather than silently misattributing data.

_OID_CLAIMS = (
    "oid",
    "http://schemas.microsoft.com/identity/claims/objectidentifier",
)
_NAME_CLAIMS = (
    "name",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
)
_EMAIL_CLAIMS = (
    "preferred_username",
    "email",
    "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress",
    "upn",
)


@dataclass
class AuthContext:
    kind: str  # "principal" | "api_key"
    entra_oid: str | None = None
    display_name: str | None = None
    email: str | None = None
    avatar_url: str | None = None


def parse_principal(header: str) -> AuthContext:
    """Decode the Easy Auth X-MS-CLIENT-PRINCIPAL header (base64 JSON
    with a claims list). Raises 401 when no oid claim is present —
    a trusted header without an identity cannot own data."""
    try:
        payload = json.loads(base64.b64decode(header, validate=False))
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(
            status_code=401, detail="Malformed principal header.") from exc
    claims = {}
    for c in payload.get("claims", []):
        if isinstance(c, dict) and c.get("typ") and c.get("val"):
            claims.setdefault(c["typ"], c["val"])
    oid = next((claims[t] for t in _OID_CLAIMS if t in claims), None)
    if not oid:
        raise HTTPException(
            status_code=401,
            detail="Principal header carries no oid claim.")
    return AuthContext(
        kind="principal",
        entra_oid=oid,
        display_name=next((claims[t] for t in _NAME_CLAIMS if t in claims),
                          None),
        email=next((claims[t] for t in _EMAIL_CLAIMS if t in claims), None),
        avatar_url=claims.get("picture"),
    )


def wealth_auth(write: bool):
    """Dependency factory: authenticate and return an AuthContext.
    Reads and writes share dual auth; writes additionally fail closed
    (503) when neither path is configured."""
    def dep(
        request: Request,
        x_api_key: str | None = Header(default=None),
        x_ms_client_principal: str | None = Header(default=None),
    ) -> AuthContext:
        # Agent path is Easy-Auth-exempt: no principal header is
        # injected there, and any header present was set by the
        # caller. API key only; never trust the header on this path.
        agent_path = request.url.path.startswith("/api/agent/")
        if not agent_path and _principal_trusted(x_ms_client_principal):
            return parse_principal(x_ms_client_principal)
        if _key_valid(x_api_key):
            return AuthContext(kind="api_key")
        if write and not os.environ.get("ZUG_DEVS_AGENT_API_KEY"):
            raise HTTPException(
                status_code=503,
                detail="Writes disabled: ZUG_DEVS_AGENT_API_KEY is not configured.")
        raise HTTPException(status_code=401,
                            detail="Authentication required.")
    return dep


def resolve_user(session, auth: AuthContext):
    """Upsert and return the app_user for this request.

    Principal: upsert by entra_oid, refreshing name/email/avatar and
    last_seen_at. API key: acts as the owner named by
    ZUG_OWNER_ENTRA_OID (row created bare if the owner has not logged in
    via browser yet; claims fill it in on first login). Unset owner
    env -> 503, never a guessed attribution.
    """
    from sqlalchemy import select

    from app.models import AppUser

    if auth.kind == "api_key":
        oid = os.environ.get("ZUG_OWNER_ENTRA_OID")
        if not oid:
            raise HTTPException(
                status_code=503,
                detail="API-key requests act as the owner, but "
                       "ZUG_OWNER_ENTRA_OID is not configured.")
        auth = AuthContext(kind="api_key", entra_oid=oid)
    user = session.scalar(
        select(AppUser).where(AppUser.entra_oid == auth.entra_oid))
    now = datetime.now(UTC)
    if user is None:
        user = AppUser(entra_oid=auth.entra_oid,
                       display_name=auth.display_name,
                       email=auth.email,
                       avatar_url=auth.avatar_url,
                       last_seen_at=now)
        session.add(user)
    else:
        if auth.display_name:
            user.display_name = auth.display_name
        if auth.email:
            user.email = auth.email
        if auth.avatar_url:
            user.avatar_url = auth.avatar_url
        user.last_seen_at = now
    session.flush()
    return user
