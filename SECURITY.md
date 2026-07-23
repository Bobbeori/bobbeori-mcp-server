# Security Policy

## Supported versions

Security fixes are applied to the latest version on `main`.

## Reporting a vulnerability

Please report suspected vulnerabilities privately to the Bobbeori maintainers.

Do not open a public issue containing:

- OAuth client secrets
- access tokens or refresh tokens
- user receipt data
- private calendar data
- production infrastructure details

## Security model

- OAuth authenticates the user.
- The backend maps OAuth identity to the Bobbeori account.
- MCP tools never ask for or accept a `user_id`.
- Mutating tools use preview-first confirmation tokens.
- Receipt, shopping, and calendar writes must not run from a vague or pre-preview confirmation.

