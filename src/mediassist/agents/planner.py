"""Planner agent."""

from __future__ import annotations

from mediassist.agents.base import BaseAgent
from mediassist.models.planning import ExecutionPlan


class PlannerAgent(BaseAgent[ExecutionPlan]):
    name = "Planner Agent"
    action = "build_plan"
    prompt_name = "planner"
    schema = ExecutionPlan

    def _audit_label(self, output: ExecutionPlan) -> str:
        return (
            f"{len(output.documents_found)} docs, "
            f"{len(output.missing_information)} gaps"
        )
