from __future__ import annotations

import json
from typing import Annotated, Any, Literal
from urllib.parse import urlparse

from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field
from starlette.responses import PlainTextResponse

from bobbeori_mcp.auth import BobbeoriTokenVerifier, validate_mcp_auth_config
from bobbeori_mcp.backend_client import backend_client
from bobbeori_mcp.confirmation import issue_preview_token, verify_preview_token
from bobbeori_mcp.contracts import InventoryItemInput, InventoryUpdateInput, ToolResult
from bobbeori_mcp.runtime import (
    EXTERNAL_CREATE,
    PREVIEW,
    READ_ONLY,
    REPLACE,
    SAVE,
    failure,
    require_access_token,
    security,
    success,
)
from bobbeori_mcp.settings import settings


def _transport_security(resource_url: str) -> TransportSecuritySettings:
    parsed = urlparse(resource_url)
    allowed_hosts = list(settings.MCP_ALLOWED_HOSTS)
    allowed_origins = list(settings.MCP_ALLOWED_ORIGINS)
    if parsed.netloc:
        allowed_hosts.append(parsed.netloc)
    if parsed.scheme and parsed.netloc:
        allowed_origins.append(f"{parsed.scheme}://{parsed.netloc}")
    if settings.MCP_DEV_TOKEN_AUTH:
        allowed_hosts.extend(["127.0.0.1:*", "localhost:*", "[::1]:*"])
        allowed_origins.extend(["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"])
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=list(dict.fromkeys(allowed_hosts)),
        allowed_origins=list(dict.fromkeys(allowed_origins)),
    )


validate_mcp_auth_config(settings)
token_verifier = BobbeoriTokenVerifier(settings)
mcp = FastMCP(
    "bobbeori",
    instructions=(
        "Use Bobbeori tools only for the authenticated user's inventory, recipes, guides, "
        "receipts, shopping lists, calendar events, and reminders. Never ask for or invent "
        "user_id. For writes, call the matching preview tool first, show warnings, get "
        "explicit confirmation, then pass its confirmation_token unchanged to commit/save/create."
    ),
    token_verifier=token_verifier,
    auth=AuthSettings(
        issuer_url=token_verifier.issuer_url,
        resource_server_url=token_verifier.resource_url,
        required_scopes=settings.MCP_REQUIRED_SCOPES,
    ),
    host="0.0.0.0",
    port=settings.MCP_PORT,
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
    transport_security=_transport_security(token_verifier.resource_url),
)


@mcp.tool(
    name="inventory.list",
    title="List refrigerator inventory",
    description="List the authenticated user's active Bobbeori refrigerator items.",
    annotations=READ_ONLY,
    meta=security("inventory:read"),
    structured_output=True,
)
async def inventory_list(
    category: Annotated[str | None, Field(description="Optional exact category filter")] = None,
    status: Annotated[str | None, Field(description="Optional status filter: normal, expiring, or expired")] = None,
    limit: Annotated[int, Field(ge=1, le=200)] = 100,
) -> ToolResult:
    try:
        token = require_access_token("inventory:read")
        data = await backend_client.request(
            "GET",
            "/inventory",
            access_token=token.token,
            params={"category": category, "status": status, "limit": limit},
        )
        return success(data)
    except Exception as exc:
        return failure(exc)


@mcp.tool(
    name="inventory.expiring",
    title="List expiring refrigerator items",
    description="List refrigerator items expiring soon or already expired.",
    annotations=READ_ONLY,
    meta=security("inventory:read"),
    structured_output=True,
)
async def inventory_expiring(days: Annotated[int, Field(ge=1, le=30)] = 7) -> ToolResult:
    try:
        token = require_access_token("inventory:read")
        data = await backend_client.request("GET", "/inventory/expiring", access_token=token.token, params={"days": days})
        return success(data)
    except Exception as exc:
        return failure(exc)


@mcp.tool(
    name="inventory.add.preview",
    title="Preview refrigerator additions",
    description=(
        "Validate 1-50 refrigerator items without saving them. Resolve storage rules and "
        "missing expiration dates, then show the exact preview before adding."
    ),
    annotations=PREVIEW,
    meta=security("inventory:write"),
    structured_output=True,
)
async def inventory_add_preview(
    items: Annotated[list[InventoryItemInput], Field(min_length=1, max_length=50)],
) -> ToolResult:
    try:
        fingerprints = [
            json.dumps(item.model_dump(mode="json"), ensure_ascii=False, sort_keys=True)
            for item in items
        ]
        if len(fingerprints) != len(set(fingerprints)):
            raise ValueError("Duplicate inventory items are not allowed in one request.")
        return await _preview(
            "inventory.add",
            "/inventory/add/preview",
            "inventory:write",
            {"items": [item.model_dump(mode="json") for item in items]},
        )
    except Exception as exc:
        return failure(exc, next_actions=["inventory.add.preview"])


@mcp.tool(
    name="inventory.add",
    title="Add refrigerator items",
    description=(
        "Atomically add the exact 1-50 items approved through inventory.add.preview. "
        "Do not call this without explicit user confirmation."
    ),
    annotations=SAVE,
    meta=security("inventory:write"),
    structured_output=True,
)
async def inventory_add(confirmation_token: str, confirmed: Literal[True]) -> ToolResult:
    try:
        return await _commit(
            "inventory.add", "/inventory/add", "inventory:write", confirmation_token, confirmed
        )
    except Exception as exc:
        return failure(exc, next_actions=["inventory.add.preview"])


@mcp.tool(
    name="inventory.update.preview",
    title="Preview refrigerator updates",
    description=(
        "Validate 1-50 partial refrigerator-item updates without saving them. Use "
        "inventory.list first when inventory IDs are unknown."
    ),
    annotations=PREVIEW,
    meta=security("inventory:write"),
    structured_output=True,
)
async def inventory_update_preview(
    items: Annotated[list[InventoryUpdateInput], Field(min_length=1, max_length=50)],
) -> ToolResult:
    try:
        if any(item.model_fields_set == {"inventory_id"} for item in items):
            raise ValueError("Each inventory update must include at least one field to change.")
        inventory_ids = [item.inventory_id for item in items]
        if len(inventory_ids) != len(set(inventory_ids)):
            raise ValueError("Duplicate inventory IDs are not allowed in one request.")
        return await _preview(
            "inventory.update",
            "/inventory/update/preview",
            "inventory:write",
            {"items": [item.as_payload() for item in items]},
        )
    except Exception as exc:
        return failure(exc, next_actions=["inventory.update.preview"])


@mcp.tool(
    name="inventory.update",
    title="Update refrigerator items",
    description=(
        "Atomically apply the exact 1-50 partial updates approved through "
        "inventory.update.preview. The operation fails if an item changed after preview."
    ),
    annotations=REPLACE,
    meta=security("inventory:write"),
    structured_output=True,
)
async def inventory_update(confirmation_token: str, confirmed: Literal[True]) -> ToolResult:
    try:
        return await _commit(
            "inventory.update", "/inventory/update", "inventory:write", confirmation_token, confirmed
        )
    except Exception as exc:
        return failure(exc, next_actions=["inventory.update.preview"])


@mcp.tool(
    name="inventory.remove.preview",
    title="Preview refrigerator removals",
    description=(
        "Validate 1-100 active refrigerator IDs without changing them. Use inventory.list "
        "first, then show the exact items and ask for confirmation."
    ),
    annotations=PREVIEW,
    meta=security("inventory:write"),
    structured_output=True,
)
async def inventory_remove_preview(
    inventory_ids: Annotated[list[int], Field(min_length=1, max_length=100)],
) -> ToolResult:
    try:
        if any(inventory_id <= 0 for inventory_id in inventory_ids):
            raise ValueError("Inventory IDs must be positive integers.")
        if len(inventory_ids) != len(set(inventory_ids)):
            raise ValueError("Duplicate inventory IDs are not allowed in one request.")
        return await _preview(
            "inventory.remove",
            "/inventory/remove/preview",
            "inventory:write",
            {"inventory_ids": inventory_ids},
        )
    except Exception as exc:
        return failure(exc, next_actions=["inventory.remove.preview"])


@mcp.tool(
    name="inventory.remove",
    title="Remove refrigerator items",
    description=(
        "Mark the exact 1-100 active items approved through inventory.remove.preview as "
        "inactive. The operation is atomic."
    ),
    annotations=REPLACE,
    meta=security("inventory:write"),
    structured_output=True,
)
async def inventory_remove(confirmation_token: str, confirmed: Literal[True]) -> ToolResult:
    try:
        return await _commit(
            "inventory.remove", "/inventory/remove", "inventory:write", confirmation_token, confirmed
        )
    except Exception as exc:
        return failure(exc, next_actions=["inventory.remove.preview"])


@mcp.tool(
    name="recipe.recommend",
    title="Recommend recipes",
    description="Recommend recipes using the authenticated user's Bobbeori refrigerator items.",
    annotations=READ_ONLY,
    meta=security("recipe:read"),
    structured_output=True,
)
async def recipe_recommend(
    limit: Annotated[int, Field(ge=1, le=30)] = 5,
    prefer_quick: Annotated[bool, Field(description="Prefer quick recipes when true")] = False,
) -> ToolResult:
    try:
        token = require_access_token("recipe:read")
        data = await backend_client.request(
            "GET",
            "/recipes/recommend",
            access_token=token.token,
            params={"limit": limit, "prefer_quick": prefer_quick},
        )
        return success(data)
    except Exception as exc:
        return failure(exc)


@mcp.tool(
    name="recipe.get",
    title="Get recipe detail",
    description="Get one Bobbeori recipe by ID.",
    annotations=READ_ONLY,
    meta=security("recipe:read"),
    structured_output=True,
)
async def recipe_get(recipe_id: Annotated[int, Field(ge=1)]) -> ToolResult:
    try:
        token = require_access_token("recipe:read")
        data = await backend_client.request("GET", f"/recipes/{recipe_id}", access_token=token.token)
        return success(data)
    except Exception as exc:
        return failure(exc)


@mcp.tool(
    name="ingredient.guide",
    title="Get ingredient guide",
    description="Look up Bobbeori food storage, nutrition, and handling guidance.",
    annotations=READ_ONLY,
    meta=security("guide:read"),
    structured_output=True,
)
async def ingredient_guide(
    query: Annotated[str, Field(min_length=1, max_length=80)],
    limit: Annotated[int, Field(ge=1, le=20)] = 5,
) -> ToolResult:
    try:
        token = require_access_token("guide:read")
        data = await backend_client.request("GET", "/guide", access_token=token.token, params={"query": query, "limit": limit})
        return success(data)
    except Exception as exc:
        return failure(exc)


async def _preview(action: str, backend_path: str, scope: str, payload: dict[str, Any]) -> ToolResult:
    token = require_access_token(scope)
    preview = await backend_client.request("POST", backend_path, access_token=token.token, json=payload)
    confirmation_token, _ = issue_preview_token(action, str(token.subject), payload)
    return success(
        {
            "preview": preview,
            "confirmation_token": confirmation_token,
            "expires_in_seconds": settings.MCP_PREVIEW_TTL_SECONDS,
        },
        warnings=preview.get("warnings") if isinstance(preview.get("warnings"), list) else [],
        requires_confirmation=True,
        next_actions=[action],
    )


async def _commit(action: str, backend_path: str, scope: str, confirmation_token: str, confirmed: bool) -> ToolResult:
    if not confirmed:
        raise ValueError("Set confirmed=true only after the user explicitly confirms the preview.")
    token = require_access_token(scope)
    payload = verify_preview_token(confirmation_token, action, str(token.subject))
    data = await backend_client.request("POST", backend_path, access_token=token.token, json=payload)
    return success(data)


@mcp.tool(
    name="receipt.preview",
    title="Preview receipt stock import",
    description="Preview adding reviewed receipt items into the refrigerator.",
    annotations=PREVIEW,
    meta=security("receipt:write"),
    structured_output=True,
)
async def receipt_preview(receipt_id: Annotated[int, Field(ge=1)], items: list[dict[str, Any]]) -> ToolResult:
    try:
        return await _preview("receipt.commit", "/receipts/preview", "receipt:write", {"receipt_id": receipt_id, "items": items})
    except Exception as exc:
        return failure(exc, next_actions=["receipt.preview"])


@mcp.tool(
    name="receipt.commit",
    title="Commit receipt stock import",
    description="Commit a previously previewed receipt stock import.",
    annotations=SAVE,
    meta=security("receipt:write"),
    structured_output=True,
)
async def receipt_commit(confirmation_token: str, confirmed: bool = False) -> ToolResult:
    try:
        return await _commit("receipt.commit", "/receipts/commit", "receipt:write", confirmation_token, confirmed)
    except Exception as exc:
        return failure(exc, next_actions=["receipt.preview"])


@mcp.tool(
    name="shopping.preview",
    title="Preview shopping list",
    description="Preview creating or updating a Bobbeori shopping list.",
    annotations=PREVIEW,
    meta=security("shopping:write"),
    structured_output=True,
)
async def shopping_preview(
    ingredients: list[dict[str, Any]] | None = None,
    recipe_id: Annotated[int | None, Field(ge=1)] = None,
    title: Annotated[str | None, Field(max_length=80)] = None,
) -> ToolResult:
    try:
        return await _preview("shopping.save", "/shopping/preview", "shopping:write", {"ingredients": ingredients or [], "recipe_id": recipe_id, "title": title})
    except Exception as exc:
        return failure(exc, next_actions=["shopping.preview"])


@mcp.tool(
    name="shopping.save",
    title="Save shopping list",
    description="Save a previously previewed Bobbeori shopping list.",
    annotations=SAVE,
    meta=security("shopping:write"),
    structured_output=True,
)
async def shopping_save(confirmation_token: str, confirmed: bool = False) -> ToolResult:
    try:
        return await _commit("shopping.save", "/shopping/save", "shopping:write", confirmation_token, confirmed)
    except Exception as exc:
        return failure(exc, next_actions=["shopping.preview"])


@mcp.tool(
    name="calendar.preview",
    title="Preview calendar event",
    description="Preview creating a Google Calendar event through Bobbeori.",
    annotations=PREVIEW,
    meta=security("calendar:write"),
    structured_output=True,
)
async def calendar_preview(
    title: Annotated[str, Field(min_length=1, max_length=120)],
    start_at: Annotated[str, Field(description="ISO datetime with timezone offset")],
    end_at: Annotated[str | None, Field(description="Optional ISO datetime with timezone offset")] = None,
    description: Annotated[str | None, Field(max_length=1000)] = None,
) -> ToolResult:
    try:
        return await _preview("calendar.create", "/calendar/preview", "calendar:write", {"title": title, "start_at": start_at, "end_at": end_at, "description": description})
    except Exception as exc:
        return failure(exc, next_actions=["calendar.preview"])


@mcp.tool(
    name="calendar.create",
    title="Create calendar event",
    description="Create a previously previewed Google Calendar event through Bobbeori.",
    annotations=EXTERNAL_CREATE,
    meta=security("calendar:write"),
    structured_output=True,
)
async def calendar_create(confirmation_token: str, confirmed: bool = False) -> ToolResult:
    try:
        return await _commit("calendar.create", "/calendar/create", "calendar:write", confirmation_token, confirmed)
    except Exception as exc:
        return failure(exc, next_actions=["calendar.preview"])


@mcp.tool(
    name="reminder.preview",
    title="Preview reminder",
    description="Preview creating a food or shopping reminder through Bobbeori.",
    annotations=PREVIEW,
    meta=security("calendar:write"),
    structured_output=True,
)
async def reminder_preview(
    reminder_type: Annotated[str, Field(description="consume_reminder or shopping_reminder")],
    title: Annotated[str, Field(min_length=1, max_length=120)],
    remind_at: Annotated[str, Field(description="ISO datetime with timezone offset")],
    description: Annotated[str | None, Field(max_length=1000)] = None,
) -> ToolResult:
    try:
        return await _preview("reminder.create", "/reminders/preview", "calendar:write", {"reminder_type": reminder_type, "title": title, "remind_at": remind_at, "description": description})
    except Exception as exc:
        return failure(exc, next_actions=["reminder.preview"])


@mcp.tool(
    name="reminder.create",
    title="Create reminder",
    description="Create a previously previewed food or shopping reminder through Bobbeori.",
    annotations=EXTERNAL_CREATE,
    meta=security("calendar:write"),
    structured_output=True,
)
async def reminder_create(confirmation_token: str, confirmed: bool = False) -> ToolResult:
    try:
        return await _commit("reminder.create", "/reminders/create", "calendar:write", confirmation_token, confirmed)
    except Exception as exc:
        return failure(exc, next_actions=["reminder.preview"])


app = mcp.streamable_http_app()


async def openai_apps_challenge(request):
    token = request.query_params.get("token", "")
    return PlainTextResponse(token)


app.add_route("/.well-known/openai-apps-challenge", openai_apps_challenge, methods=["GET"])

