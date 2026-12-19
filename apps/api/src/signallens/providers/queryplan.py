"""QueryPlan：确定性、有预算上限的查询计划。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class QueryStep:
    provider: str
    operation: str  # search | fetch | detect
    payload: dict[str, Any]
    query: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"provider": self.provider, "operation": self.operation, "query": self.query}


@dataclass
class QueryPlan:
    run_kind: str  # discovery | enrichment
    steps: list[QueryStep] = field(default_factory=list)
    max_queries: int = 8
    max_results_per_query: int = 8

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_kind": self.run_kind,
            "max_queries": self.max_queries,
            "max_results_per_query": self.max_results_per_query,
            "steps": [step.to_dict() for step in self.steps],
        }

    @property
    def query_count(self) -> int:
        return sum(1 for step in self.steps if step.operation == "search")


def build_query_plan(
    keywords: list[str],
    *,
    run_kind: str,
    provider_order: list[str],
    max_queries: int = 8,
    max_results_per_query: int = 8,
) -> QueryPlan:
    """按 ICP 关键词 × provider 顺序生成有限查询计划；确定性且可重放。"""
    plan = QueryPlan(run_kind=run_kind, max_queries=max_queries, max_results_per_query=max_results_per_query)
    used = 0
    for provider in provider_order:
        for keyword in keywords:
            if used >= max_queries:
                return plan
            plan.steps.append(QueryStep(provider=provider, operation="search", payload={}, query=keyword))
            used += 1
    return plan
