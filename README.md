# Bobbeori MCP Server

Bobbeori MCP Server connects Bobbeori's food-management features to ChatGPT, Codex, Claude, and other MCP-compatible agents through OAuth-protected, preview-first tools.

This repository owns the external Agent/MCP boundary only. Bobbeori product logic, database access, OCR, recipe search, shopping, and calendar persistence stay in the main Bobbeori backend.

## Tools

- `inventory.list`
- `inventory.expiring`
- `recipe.recommend`
- `recipe.get`
- `ingredient.guide`
- `receipt.preview`
- `receipt.commit`
- `shopping.preview`
- `shopping.save`
- `calendar.preview`
- `calendar.create`
- `reminder.preview`
- `reminder.create`

Write actions must use the preview-first flow:

1. Call `*.preview`.
2. Show the preview and warnings to the user.
3. Ask for explicit confirmation.
4. Pass the returned `confirmation_token` unchanged to the matching write tool.

## Architecture

```text
ChatGPT / Codex / Claude
        |
        | MCP + OAuth
        v
bobbeori-mcp-server
        |
        | Bearer token + bridge API
        v
Bobbeori backend
        |
        v
Postgres / Neo4j / S3 / Google Calendar
```

The MCP server calls the Bobbeori backend through `BOBBEORI_API_BASE_URL` and the bridge prefix `BOBBEORI_MCP_API_PREFIX`.

Default bridge prefix:

```text
/api/v1/mcp
```

## Required backend bridge contract

The backend should expose these OAuth-aware bridge endpoints:

```text
GET  /api/v1/mcp/inventory
GET  /api/v1/mcp/inventory/expiring
GET  /api/v1/mcp/recipes/recommend
GET  /api/v1/mcp/recipes/{recipe_id}
GET  /api/v1/mcp/guide

POST /api/v1/mcp/receipts/preview
POST /api/v1/mcp/receipts/commit

POST /api/v1/mcp/shopping/preview
POST /api/v1/mcp/shopping/save

POST /api/v1/mcp/calendar/preview
POST /api/v1/mcp/calendar/create

POST /api/v1/mcp/reminders/preview
POST /api/v1/mcp/reminders/create
```

## Local run

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
copy .env.example .env
uvicorn bobbeori_mcp.server:app --host 0.0.0.0 --port 8001
```

## Docker

```powershell
docker build -t bobbeori-mcp-server .
docker run --env-file .env -p 8001:8001 bobbeori-mcp-server
```

## OAuth smoke test

```powershell
$env:MCP_ACCESS_TOKEN="<oauth-access-token>"
py scripts/test_mcp_oauth.py `
  --mcp-url https://mcp.bobbeori.com/mcp `
  --resource-url https://mcp.bobbeori.com
```
