"""RMS schedulability analysis.

Computes total utilization U = sum(C_i / T_i) and compares it with the
Liu and Layland sufficient bound U <= n (2^(1/n) - 1).

Interpretation rules (stated to the user and tested):

* **Guaranteed.** U is at or below the bound and the classic assumptions hold.
  The bound is *sufficient*, so the task set is schedulable under RMS.
* **Inconclusive.** U is above the bound. The test says nothing either way,
  so the task set may still be schedulable. Simulation can show whether it is.
* **Overloaded.** U > 1. The processor cannot supply the required execution
  time, so under the classic model (deadline = period) no algorithm can meet
  every deadline in the long run.
* **Not applicable.** Some classic assumption is violated (for example
  D != T or an aperiodic task), so the bound does not apply.

Classic assumptions of the Liu and Layland bound:

1. Tasks are periodic, with known and fixed periods.
2. Each job must finish before the next job of the same task is released (D = T).
3. Tasks are independent: no shared resources, locks or precedence.
4. Each task's execution time is constant and known in advance.
5. Preemption is allowed at any time, with zero overhead.
6. Priorities are fixed and assigned by period (rate monotonic).

Assumption 4 is met by construction (C is an input). Assumption 3 holds
because the simulator has no resources. Assumption 5 holds because context
switches are free in this model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .models import Task
from .workloads import hyperperiod

VERDICT_GUARANTEED = "guaranteed"
VERDICT_INCONCLUSIVE = "inconclusive"
VERDICT_OVERLOADED = "overloaded"
VERDICT_NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True)
class AssumptionCheck:
    label: str
    satisfied: bool
    detail: str


@dataclass(frozen=True)
class TaskUtilization:
    name: str
    execution: int
    period: Optional[int]
    utilization: float


@dataclass(frozen=True)
class SchedulabilityReport:
    task_count: int
    utilization: float
    bound: float
    verdict: str
    headline: str
    explanation: str
    hyperperiod: Optional[int]
    per_task: list[TaskUtilization] = field(default_factory=list)
    assumptions: list[AssumptionCheck] = field(default_factory=list)


def liu_layland_bound(n: int) -> float:
    """Return n (2^(1/n) - 1). For n = 1 the bound is 1.0."""
    if n < 1:
        raise ValueError("The bound is defined for at least one task.")
    return n * (2 ** (1 / n) - 1)


def analyse_rms(tasks: list[Task]) -> SchedulabilityReport:
    """Run the RMS utilization test and explain the result."""
    n = len(tasks)
    per_task = [
        TaskUtilization(t.name, t.execution, t.period, t.utilization) for t in tasks
    ]
    total_u = sum(t.utilization for t in tasks)
    bound = liu_layland_bound(n)
    lcm = hyperperiod(tasks)

    assumptions = [
        AssumptionCheck(
            "A1: every task is periodic",
            all(t.is_periodic for t in tasks),
            "All tasks have a period." if all(t.is_periodic for t in tasks)
            else "At least one task is aperiodic, so there is no period to rank by.",
        ),
        AssumptionCheck(
            "A2: deadline equals period (D = T)",
            all(t.relative_deadline == t.period for t in tasks if t.is_periodic),
            "Every relative deadline equals its period."
            if all(t.relative_deadline == t.period for t in tasks if t.is_periodic)
            else "At least one task has a deadline shorter or longer than its period.",
        ),
        AssumptionCheck(
            "A3: tasks are independent",
            True,
            "The model has no shared resources, locks or precedence constraints.",
        ),
        AssumptionCheck(
            "A4: execution times are fixed and known",
            True,
            "Each execution time is a single value entered by the user.",
        ),
        AssumptionCheck(
            "A5: preemption is free",
            True,
            "Context-switch overhead is zero in this simulator.",
        ),
        AssumptionCheck(
            "A6: priorities follow periods",
            True,
            "Priorities are assigned by period, shortest first.",
        ),
    ]

    all_periodic = all(t.is_periodic for t in tasks)
    deadlines_match = all(t.relative_deadline == t.period for t in tasks if t.is_periodic)

    if not all_periodic or not deadlines_match:
        verdict = VERDICT_NOT_APPLICABLE
        headline = "Bound not applicable"
        explanation = (
            "The Liu and Layland bound assumes periodic tasks with deadline equal to period. "
            "This task set breaks at least one of those assumptions, so the utilization test "
            f"cannot be used. The utilization is {total_u:.4f}; use the simulation to observe "
            "deadline behaviour instead."
        )
    elif total_u > 1.0:
        verdict = VERDICT_OVERLOADED
        headline = "Overloaded: U exceeds 1"
        explanation = (
            f"Total utilization is {total_u:.4f}, which is greater than 1. The CPU cannot "
            "provide enough execution time, so some deadline must be missed in the long run "
            "for any scheduling algorithm. The bound of "
            f"{bound:.4f} does not help here."
        )
    elif total_u <= bound:
        verdict = VERDICT_GUARANTEED
        headline = "Schedulable: guaranteed by the RMS bound"
        explanation = (
            f"Total utilization {total_u:.4f} is at most the bound {bound:.4f} for n = {n}. "
            "Because the bound is sufficient, every job of every task meets its deadline "
            "under RMS, given the assumptions above."
        )
    else:
        verdict = VERDICT_INCONCLUSIVE
        headline = "Inconclusive: bound exceeded"
        explanation = (
            f"Total utilization {total_u:.4f} is above the bound {bound:.4f} for n = {n}. "
            "The test does not prove the task set unschedulable. Many such sets are still "
            "schedulable under RMS, so run the simulation to check for deadline misses."
        )

    return SchedulabilityReport(
        task_count=n,
        utilization=total_u,
        bound=bound,
        verdict=verdict,
        headline=headline,
        explanation=explanation,
        hyperperiod=lcm,
        per_task=per_task,
        assumptions=assumptions,
    )
