from __future__ import annotations

import os
from dataclasses import dataclass, field


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _csv(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    BOBBEORI_API_BASE_URL: str = os.getenv("BOBBEORI_API_BASE_URL", "https://api.bobbeori.com").rstrip("/")
    BOBBEORI_MCP_API_PREFIX: str = os.getenv("BOBBEORI_MCP_API_PREFIX", "/api/v1/mcp").strip().rstrip("/")

    MCP_PORT: int = int(os.getenv("MCP_PORT", "8001"))
    MCP_DEV_TOKEN_AUTH: bool = _bool("MCP_DEV_TOKEN_AUTH")
    MCP_ISSUER_URL: str = os.getenv("MCP_ISSUER_URL", "").rstrip("/")
    MCP_RESOURCE_URL: str = os.getenv("MCP_RESOURCE_URL", "").rstrip("/")
    MCP_JWKS_URL: str = os.getenv("MCP_JWKS_URL", "")
    MCP_USERINFO_URL: str = os.getenv("MCP_USERINFO_URL", "")
    MCP_JWT_AUDIENCE: str = os.getenv("MCP_JWT_AUDIENCE", "")
    MCP_JWT_ALGORITHMS: list[str] = field(default_factory=lambda: _csv("MCP_JWT_ALGORITHMS", "RS256"))
    MCP_SCOPE_PREFIX: str = os.getenv("MCP_SCOPE_PREFIX", "bobbeori-mcp").strip().rstrip("/")
    MCP_SUPPORTED_SCOPES: list[str] = field(init=False)
    MCP_REQUIRED_SCOPES: list[str] = field(init=False)
    MCP_JWKS_CACHE_SECONDS: int = int(os.getenv("MCP_JWKS_CACHE_SECONDS", "300"))
    MCP_PREVIEW_TOKEN_SECRET: str = os.getenv("MCP_PREVIEW_TOKEN_SECRET", os.getenv("JWT_SECRET_KEY", ""))
    MCP_PREVIEW_TTL_SECONDS: int = int(os.getenv("MCP_PREVIEW_TTL_SECONDS", "600"))
    MCP_ALLOWED_HOSTS: list[str] = field(default_factory=lambda: _csv("MCP_ALLOWED_HOSTS"))
    MCP_ALLOWED_ORIGINS: list[str] = field(default_factory=lambda: _csv("MCP_ALLOWED_ORIGINS"))

    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")

    def __post_init__(self) -> None:
        default_scopes = (
            f"{self.MCP_SCOPE_PREFIX}/inventory.read,"
            f"{self.MCP_SCOPE_PREFIX}/inventory.write,"
            f"{self.MCP_SCOPE_PREFIX}/recipe.read,"
            f"{self.MCP_SCOPE_PREFIX}/guide.read,"
            f"{self.MCP_SCOPE_PREFIX}/receipt.write,"
            f"{self.MCP_SCOPE_PREFIX}/shopping.write,"
            f"{self.MCP_SCOPE_PREFIX}/calendar.write"
        )
        object.__setattr__(self, "MCP_SUPPORTED_SCOPES", _csv("MCP_SUPPORTED_SCOPES", default_scopes))
        object.__setattr__(self, "MCP_REQUIRED_SCOPES", _csv("MCP_REQUIRED_SCOPES", default_scopes))


settings = Settings()

