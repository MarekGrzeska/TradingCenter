"""The Guardian's Open Platform: the whole article of an item the feed only introduced."""

from __future__ import annotations

# App Service does not hand an empty value for a Key Vault reference it cannot resolve — it hands the reference
# itself, as text. Sent to the Guardian as a key, that would be a request with a secret's *name* in it.
_UNRESOLVED_PREFIX = "@Microsoft.KeyVault("


def key_problem(key: str | None) -> str | None:
    """Why there is no usable key, or `None` when there is one. The key itself is never part of the answer."""
    if key is None or not key.strip():
        return "no API key configured"
    if key.strip().startswith(_UNRESOLVED_PREFIX):
        return "API key is an unresolved Key Vault reference"
    return None
