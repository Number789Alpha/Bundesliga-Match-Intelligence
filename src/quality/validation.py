"""DQ gate enforcement helper."""

from __future__ import annotations


def has_blocking_errors(dq_results: list[dict]) -> list[dict]:
    """Return any failed ERROR-severity DQ rules that must stop mart refresh."""
    return [r for r in dq_results if r["severity"] == "ERROR" and not r["passed"]]
