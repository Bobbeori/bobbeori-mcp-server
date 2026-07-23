from bobbeori_mcp.runtime import oauth_scope


def test_oauth_scope_normalizes_colon() -> None:
    assert oauth_scope("inventory:read") == "bobbeori-mcp/inventory.read"

