"""Drug Interaction tool.

Checks medication pairs against a local curated dataset. The dataset is NOT
exhaustive: a pair that is absent yields ``interaction_found=False`` with an
explicit recommendation that this is not a guarantee of safety — the system
never asserts safety it cannot evidence.
"""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path
from typing import Protocol

from mediassist.models.tools import DrugInteractionResult, InteractionSeverity

_DATA = Path(__file__).parent / "data" / "drug_interactions.json"


def _normalise(name: str) -> str:
    return name.strip().lower()


class DrugInteractionSource(Protocol):
    """A source of pairwise drug-interaction knowledge."""

    def lookup(self, drug_a: str, drug_b: str) -> DrugInteractionResult: ...


class JsonDrugInteractionSource:
    """Local-JSON-backed interaction source (order-independent, alias-aware)."""

    def __init__(self, path: Path = _DATA) -> None:
        raw = json.loads(path.read_text(encoding="utf-8"))
        self._aliases: dict[str, str] = {
            _normalise(k): _normalise(v) for k, v in raw.get("aliases", {}).items()
        }
        # Key each interaction by the frozenset of the two canonical names.
        self._index: dict[frozenset[str], dict] = {}
        for entry in raw.get("interactions", []):
            a = self._canonical(entry["drug_a"])
            b = self._canonical(entry["drug_b"])
            self._index[frozenset((a, b))] = entry

    def _canonical(self, name: str) -> str:
        n = _normalise(name)
        return self._aliases.get(n, n)

    def lookup(self, drug_a: str, drug_b: str) -> DrugInteractionResult:
        a, b = self._canonical(drug_a), self._canonical(drug_b)
        entry = self._index.get(frozenset((a, b)))
        if entry is None:
            return DrugInteractionResult(
                drug_a=drug_a,
                drug_b=drug_b,
                interaction_found=False,
                severity=InteractionSeverity.NONE,
                recommendation=(
                    "No interaction found in the local dataset. This is NOT a "
                    "guarantee of safety; verify against a full reference."
                ),
            )
        return DrugInteractionResult(
            drug_a=drug_a,
            drug_b=drug_b,
            interaction_found=True,
            severity=InteractionSeverity(entry["severity"]),
            recommendation=entry["recommendation"],
        )


class DrugInteractionTool:
    """Checks individual pairs or all pairs in a medication list."""

    name = "Drug Interaction Tool"

    def __init__(self, source: DrugInteractionSource | None = None) -> None:
        self._source = source or JsonDrugInteractionSource()

    def check(self, drug_a: str, drug_b: str) -> DrugInteractionResult:
        return self._source.lookup(drug_a, drug_b)

    def check_pairs(self, medications: list[str]) -> list[DrugInteractionResult]:
        """Return only the pairs with a known interaction."""
        results: list[DrugInteractionResult] = []
        seen = {m for m in (x.strip() for x in medications) if m}
        for a, b in combinations(sorted(seen, key=str.lower), 2):
            res = self._source.lookup(a, b)
            if res.interaction_found:
                results.append(res)
        return results
