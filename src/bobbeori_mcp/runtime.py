from __future__ import annotations

from typing import Any

import httpx
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.types import ToolAnnotations

from bobbeori_mcp.contracts import ToolResult
from bobbeori_mcp.settings import settings


READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)
PREVIEW = ToolAnnotations(
    readOnlyHint=True,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)
SAVE = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)
REPLACE = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=True,
    idempotentHint=True,
    openWorldHint=False,
)
EXTERNAL_CREATE = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=True,
)


def oauth_scope(scope: str) -> str:
    return f"{settings.MCP_SCOPE_PREFIX}/{scope.replace(':', '.')}"


def security(scope: str) -> dict[str, Any]:
    return {"securitySchemes": [{"type": "oauth2", "scopes": [oauth_scope(scope)]}]}


def require_access_token(scope: str) -> AccessToken:
    token = get_access_token()
    if token is None or token.subject is None:
        raise PermissionError("Bobbeori account authentication is required.")
    required_scope = oauth_scope(scope)
    if required_scope not in token.scopes:
        raise PermissionError(f"The access token is missing the {required_scope} scope.")
    return token


def success(
    data: dict[str, Any],
    *,
    warnings: list[str] | None = None,
    requires_confirmation: bool = False,
    next_actions: list[str] | None = None,
) -> ToolResult:
    return ToolResult(
        success=True,
        data=data,
        warnings=warnings or [],
        requires_confirmation=requires_confirmation,
        next_actions=next_actions or [],
    )


def failure(exc: Exception, *, next_actions: list[str] | None = None) -> ToolResult:
    if isinstance(exc, httpx.HTTPStatusError):
        message = _http_error_message(exc)
    elif isinstance(exc, (LookupError, ValueError, PermissionError)):
        message = str(exc)
    else:
        message = "Bobbeori could not complete the operation. Please try again."
    return ToolResult(success=False, warnings=[message], next_actions=next_actions or [])


def _http_error_message(exc: httpx.HTTPStatusError) -> str:
    try:
        data = exc.response.json()
    except ValueError:
        return exc.response.text or f"Bobbeori backend returned HTTP {exc.response.status_code}."
    detail = data.get("detail") if isinstance(data, dict) else None
    return str(detail or f"Bobbeori backend returned HTTP {exc.response.status_code}.")

