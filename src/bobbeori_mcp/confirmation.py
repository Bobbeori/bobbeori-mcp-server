from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from jose import JWTError, jwt

from bobbeori_mcp.settings import settings


class PreviewTokenError(ValueError):
    """Raised when a preview confirmation token cannot be used."""


def issue_preview_token(action: str, subject: str, payload: dict[str, Any]) -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    preview_id = f"preview_{uuid4().hex}"
    token = jwt.encode(
        {
            "type": "bobbeori_mcp_preview",
            "jti": preview_id,
            "sub": subject,
            "action": action,
            "payload": payload,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(seconds=settings.MCP_PREVIEW_TTL_SECONDS)).timestamp()),
        },
        settings.MCP_PREVIEW_TOKEN_SECRET,
        algorithm="HS256",
    )
    return token, preview_id


def verify_preview_token(token: str, action: str, subject: str) -> dict[str, Any]:
    try:
        claims = jwt.decode(token, settings.MCP_PREVIEW_TOKEN_SECRET, algorithms=["HS256"])
    except JWTError as exc:
        raise PreviewTokenError("The preview token is invalid or expired. Run preview again.") from exc

    if claims.get("type") != "bobbeori_mcp_preview":
        raise PreviewTokenError("The confirmation token is not a Bobbeori preview token.")
    if claims.get("action") != action:
        raise PreviewTokenError(f"This preview token cannot be used for {action}.")
    if str(claims.get("sub")) != str(subject):
        raise PreviewTokenError("This preview belongs to another Bobbeori account.")
    payload = claims.get("payload")
    if not isinstance(payload, dict):
        raise PreviewTokenError("The preview token payload is incomplete. Run preview again.")
    return payload

