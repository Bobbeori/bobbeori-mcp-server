# Contributing

Thanks for helping improve Bobbeori MCP Server.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
pytest -q
```

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
pytest -q
```

## Pull requests

- Keep the MCP server independent from Bobbeori backend internals.
- Do not import `app.backend.*` from the main Bobbeori repository.
- Use `backend_client.py` and the bridge API for Bobbeori product data.
- Keep write tools preview-first.
- Add or update tests for non-trivial logic.

## Security

Do not commit `.env`, OAuth secrets, API keys, receipt images, or user data.

