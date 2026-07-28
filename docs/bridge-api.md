# Bobbeori MCP bridge API

The MCP server should not import Bobbeori backend code directly. It calls the Bobbeori backend through a small OAuth-aware bridge API.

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

Default bridge prefix:

```text
/api/v1/mcp
```

## Endpoints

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

## Rules

- The backend resolves the authenticated Bobbeori account from the bearer token.
- The MCP server never sends or invents `user_id`.
- Preview endpoints return a preview payload and warnings.
- Confirmed endpoints perform the mutation after the MCP server verifies the `confirmation_token`.
- Backend responses should be JSON objects.

## Inventory write implementation

The production Bobbeori service does not expose additional REST endpoints for
`inventory.add`, `inventory.update`, or `inventory.remove`. Its MCP server runs
inside the existing backend and calls the inventory domain service directly.
The bridge endpoints above describe only the standalone adapter in this
repository; they are not APIs that the production service must add.

The public inventory-write behavior is defined by the MCP tools:

- Preview validates the authenticated user's complete batch without persisting it.
- Add resolves the storage method and computes a missing expiration date before
  issuing the confirmation token.
- Update previews before/after values and fails if an item changed after preview.
- Remove marks active items inactive rather than physically deleting their rows.
- Confirmed batches are all-or-nothing and retrying the same confirmed action
  returns the stored result instead of applying it twice.

