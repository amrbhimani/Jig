"""Shared conventions: JSON output and errors. Standard library only, so it imports fast."""

from __future__ import annotations

import json
import sys
from typing import Any


class JigError(Exception):
    """An expected failure with a stable code, reported to agents as JSON.

    code: short snake_case identifier, e.g. "selector_no_match".
    data: extra fields that help the caller fix the problem (names, numbers with unit suffixes).
    """

    def __init__(self, code: str, message: str, **data: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data

    def to_dict(self) -> dict[str, Any]:
        return {"ok": False, "error": {"code": self.code, "message": self.message, **self.data}}


def round_floats(obj: Any, digits: int = 4) -> Any:
    """Round every float in a nested structure. Keeps tool output short and stable."""
    if isinstance(obj, float):
        return round(obj, digits)
    if isinstance(obj, dict):
        return {k: round_floats(v, digits) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [round_floats(v, digits) for v in obj]
    return obj


def emit(obj: Any, *, digits: int = 4, stream=None) -> None:
    """Print one compact JSON document. Every CLI command ends with exactly one call. NaN and
    Infinity never reach it: they become null, listed under `not_finite` (jig.errors.finite)."""
    from jig.errors import finite

    stream = stream or sys.stdout
    json.dump(finite(round_floats(obj, digits)), stream, separators=(",", ":"), sort_keys=False, allow_nan=False)
    stream.write("\n")
