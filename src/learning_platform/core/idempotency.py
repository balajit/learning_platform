"""Shared validation for Resource-scoped idempotency keys."""

from __future__ import annotations


class IdempotencyKeyValidationError(ValueError):
    """The request idempotency key is missing or outside the application contract."""


def normalize_idempotency_key(value: str | None) -> str:
    """Normalize a required printable-ASCII key with a bounded length."""
    if value is None:
        raise IdempotencyKeyValidationError("Idempotency-Key is required")
    normalized = value.strip()
    if not 1 <= len(normalized) <= 128:
        raise IdempotencyKeyValidationError("Idempotency-Key must contain 1..128 characters")
    if any(ord(character) < 0x20 or ord(character) > 0x7E for character in normalized):
        raise IdempotencyKeyValidationError("Idempotency-Key must contain printable ASCII")
    return normalized
