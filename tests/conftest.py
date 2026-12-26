import pytest


@pytest.fixture(autouse=True)
def owner_oid(monkeypatch):
    """API-key requests act as the owner; tests configure one.
    Individual tests may delenv to exercise the 503 path."""
    monkeypatch.setenv("ZUG_OWNER_ENTRA_OID", "test-owner-oid")
