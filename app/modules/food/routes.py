"""Food module — /api/food/*

Planned behavior (stub for now):
- GET  /api/food/inventory   Current counts by item, with running-short
                             flags against per-item thresholds.
- POST /api/food/counts      Record a count (full count or delta).
                             Idempotent via a client-supplied key.
- GET  /api/food/cadence     Subscription cadence (weekly groceries,
                             periodic deliveries) and next expected dates.

The app shows counts and warnings only. Ordering always stays a human,
approval-gated action outside this app.
"""


from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth import require_api_key

router = APIRouter()


class InventoryItem(BaseModel):
    name: str
    quantity: float
    unit: str
    running_short: bool = False


class Inventory(BaseModel):
    items: list[InventoryItem]
    note: str


class CountUpdate(BaseModel):
    name: str = Field(min_length=1)
    quantity: float = Field(ge=0)
    unit: str = Field(min_length=1)
    idempotency_key: str = Field(
        min_length=1, description="Client-supplied dedupe key"
    )
    note: str | None = None


@router.get("/inventory", response_model=Inventory)
def inventory() -> Inventory:
    """Stub inventory. TODO: read from the food schema in Lakebase."""
    return Inventory(
        items=[],
        note="Stub: counts land with the food schema and first opening count.",
    )


@router.post(
    "/counts", status_code=202, dependencies=[Depends(require_api_key)]
)
def record_count(update: CountUpdate) -> dict:
    """Stub count endpoint. TODO: persist to the food schema."""
    return {
        "accepted": True,
        "name": update.name,
        "idempotency_key": update.idempotency_key,
        "note": "Stub: not yet persisted.",
    }
