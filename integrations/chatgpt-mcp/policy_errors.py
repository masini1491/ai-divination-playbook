"""Structured, privacy-preserving preflight validation errors.

Only deterministic field names and public expected values leave the server;
never echo a submitted question, malformed ID or private input value.
"""
from __future__ import annotations
from typing import Any


class PolicyInputError(ValueError):
    """Caller-correctable input issue guaranteed to precede any random cast."""

    def __init__(self, reason_code: str, field: str, expected: Any,
                 item_index: int | None = None):
        super().__init__(reason_code)
        self.reason_code = reason_code
        self.field = field
        self.expected = expected
        self.item_index = item_index

    def as_response(self) -> dict:
        result = {
            "status": "invalid_input",
            "reason_code": self.reason_code,
            "field": self.field,
            "expected": self.expected,
            "cast_executed": False,
        }
        if self.item_index is not None:
            result["item_index"] = self.item_index
        return result
