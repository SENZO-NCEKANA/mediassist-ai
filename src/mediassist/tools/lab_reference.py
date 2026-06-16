"""Lab Reference tool.

Interprets a lab value against its reference range. It only DESCRIBES the value
relative to the range (e.g. "elevated above reference range") and flags critical
values — it never diagnoses. Unknown tests or unparseable values are returned as
UNKNOWN, deferring to the clinician rather than guessing.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from mediassist.models.tools import LabFlag, LabInterpretation

_DATA = Path(__file__).parent / "data" / "lab_reference_ranges.json"
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def _normalise(name: str) -> str:
    return name.strip().lower()


def _parse_value(value: str | float | int | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = _NUMBER.search(str(value))
    return float(match.group()) if match else None


class LabRange(BaseModel):
    unit: str | None = None
    low: float | None = None
    high: float | None = None
    critical_low: float | None = None
    critical_high: float | None = None


class LabReferenceSource(Protocol):
    """A source of laboratory reference ranges."""

    def get_range(self, test_name: str) -> LabRange | None: ...


class JsonLabReferenceSource:
    """Local-JSON-backed reference ranges (alias-aware)."""

    def __init__(self, path: Path = _DATA) -> None:
        raw = json.loads(path.read_text(encoding="utf-8"))
        self._aliases = {
            _normalise(k): _normalise(v) for k, v in raw.get("aliases", {}).items()
        }
        self._tests = {
            _normalise(k): LabRange(**v) for k, v in raw.get("tests", {}).items()
        }

    def get_range(self, test_name: str) -> LabRange | None:
        n = _normalise(test_name)
        n = self._aliases.get(n, n)
        return self._tests.get(n)


class LabReferenceTool:
    """Interprets lab values vs reference ranges (describe-only, never diagnose)."""

    name = "Lab Reference Tool"

    def __init__(self, source: LabReferenceSource | None = None) -> None:
        self._source = source or JsonLabReferenceSource()

    def interpret(
        self,
        name: str,
        value: str | float | int | None,
        unit: str | None = None,
    ) -> LabInterpretation:
        rng = self._source.get_range(name)
        parsed = _parse_value(value)

        if rng is None or parsed is None:
            reason = (
                "No reference range available"
                if rng is None
                else "Value could not be parsed"
            )
            return LabInterpretation(
                name=name,
                value=parsed,
                unit=unit or (rng.unit if rng else None),
                reference_low=rng.low if rng else None,
                reference_high=rng.high if rng else None,
                flag=LabFlag.UNKNOWN,
                description=f"{reason}; clinician interpretation required.",
            )

        flag = self._classify(parsed, rng)
        return LabInterpretation(
            name=name,
            value=parsed,
            unit=unit or rng.unit,
            reference_low=rng.low,
            reference_high=rng.high,
            flag=flag,
            description=self._describe(name, flag, rng),
        )

    def interpret_many(
        self, items: list[tuple[str, str | float | int | None, str | None]]
    ) -> list[LabInterpretation]:
        return [self.interpret(n, v, u) for n, v, u in items]

    # --- internals ------------------------------------------------------------

    @staticmethod
    def _classify(value: float, rng: LabRange) -> LabFlag:
        if rng.critical_low is not None and value <= rng.critical_low:
            return LabFlag.CRITICAL_LOW
        if rng.critical_high is not None and value >= rng.critical_high:
            return LabFlag.CRITICAL_HIGH
        if rng.low is not None and value < rng.low:
            return LabFlag.LOW
        if rng.high is not None and value > rng.high:
            return LabFlag.HIGH
        return LabFlag.NORMAL

    @staticmethod
    def _describe(name: str, flag: LabFlag, rng: LabRange) -> str:
        ref = ""
        if rng.low is not None and rng.high is not None:
            unit = f" {rng.unit}" if rng.unit else ""
            ref = f" (reference {rng.low}-{rng.high}{unit})"
        label = name.capitalize()
        match flag:
            case LabFlag.NORMAL:
                return f"{label} within reference range{ref}."
            case LabFlag.HIGH:
                return f"{label} elevated above reference range{ref}."
            case LabFlag.LOW:
                return f"{label} below reference range{ref}."
            case LabFlag.CRITICAL_HIGH:
                return f"{label} CRITICALLY high, above reference range{ref}."
            case LabFlag.CRITICAL_LOW:
                return f"{label} CRITICALLY low, below reference range{ref}."
            case _:
                return f"{label}: clinician interpretation required."
