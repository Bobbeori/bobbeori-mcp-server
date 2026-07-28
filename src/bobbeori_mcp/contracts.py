from __future__ import annotations

from datetime import date
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class ToolResult(BaseModel):
    """Stable response envelope returned by every Bobbeori MCP tool."""

    success: bool
    data: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    requires_confirmation: bool = False
    next_actions: list[str] = Field(default_factory=list)
    trace_id: str = Field(default_factory=lambda: f"trace_{uuid4().hex}")


class InventoryItemInput(BaseModel):
    """One refrigerator item accepted by the inventory write tools."""

    name: str = Field(min_length=1)
    category: str | None = None
    quantity: float = Field(default=1, gt=0)
    unit: str = "개"
    storage_method: str | None = None
    purchase_date: date | None = None
    expiration_date: date | None = None


class InventoryUpdateInput(BaseModel):
    """A partial update for an existing refrigerator item."""

    inventory_id: int = Field(gt=0)
    name: str | None = Field(default=None, min_length=1)
    category: str | None = None
    quantity: float | None = Field(default=None, gt=0)
    unit: str | None = None
    storage_method: str | None = None
    purchase_date: date | None = None
    expiration_date: date | None = None

    def as_payload(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude_unset=True)

