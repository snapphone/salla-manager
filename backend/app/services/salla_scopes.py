"""Shared interpretation of Salla OAuth scopes."""

from collections.abc import Iterable


def effective_salla_scopes(granted_scopes: Iterable[str] | None) -> set[str]:
    """Return explicitly granted scopes plus read capabilities implied by read_write.

    The original grants remain stored unchanged; this function only derives
    capabilities for authorization checks.
    """
    effective = {scope for scope in (granted_scopes or ()) if isinstance(scope, str)}
    for scope in tuple(effective):
        if scope.endswith(".read_write"):
            effective.add(f"{scope[:-len('.read_write')]}.read")
    return effective


def has_salla_scope(granted_scopes: Iterable[str] | None, required_scope: str) -> bool:
    """Check an OAuth capability without allowing read grants to imply writes."""
    return required_scope in effective_salla_scopes(granted_scopes)
