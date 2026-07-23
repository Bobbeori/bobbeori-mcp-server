from __future__ import annotations

from typing import Any

import httpx

from bobbeori_mcp.settings import settings


class BobbeoriBackendClient:
    """Thin client for Bobbeori backend MCP bridge endpoints."""

    def __init__(self) -> None:
        self.base_url = settings.BOBBEORI_API_BASE_URL
        self.prefix = settings.BOBBEORI_MCP_API_PREFIX

    async def request(
        self,
        method: str,
        path: str,
        *,
        access_token: str,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}{self.prefix}{path}"
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.request(
                method,
                url,
                headers={"Authorization": f"Bearer {access_token}"},
                params=_clean(params),
                json=json,
            )
            response.raise_for_status()
            if not response.content:
                return {}
            data = response.json()
            return data if isinstance(data, dict) else {"items": data}


def _clean(values: dict[str, Any] | None) -> dict[str, Any] | None:
    if values is None:
        return None
    return {key: value for key, value in values.items() if value is not None}


backend_client = BobbeoriBackendClient()

