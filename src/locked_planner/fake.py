"""A scripted stand-in for the Anthropic client, so tests and dry runs need no API key.

It returns canned outputs keyed by the requested output schema. Nothing here calls a model.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace


@dataclass
class _Usage:
    input_tokens: int = 1200
    output_tokens: int = 300


class FakeClient:
    def __init__(self, script: dict):
        """script maps an output schema name (e.g. 'PlanSelection') to a value or a list of values
        returned in order. A value may be a pydantic instance or a callable(kwargs) -> instance."""
        self.script = {k: (list(v) if isinstance(v, list) else v) for k, v in script.items()}
        self.calls: list[dict] = []
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, **kwargs):
        self.calls.append(kwargs)
        name = kwargs["output_format"].__name__
        if name not in self.script and name == "SafetyCheck":
            # Unscripted English safety check: no risk found. Tests about safety script it.
            from .schema import SafetyCheck
            return SimpleNamespace(parsed_output=SafetyCheck(findings=[]), stop_reason="end_turn", usage=_Usage())
        item = self.script[name]
        if isinstance(item, list):
            item = item.pop(0) if len(item) > 1 else item[0]
        value = item(kwargs) if callable(item) else item
        return SimpleNamespace(parsed_output=value, stop_reason="end_turn", usage=_Usage())
