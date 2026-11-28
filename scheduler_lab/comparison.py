"""Algorithm Comparison Laboratory (extra feature 1).

Runs compatible algorithms on the same workload and builds a side-by-side
metric table. A metric that does not apply to an algorithm is reported as
N/A and is never compared, so the table does not mislead:

* Deadline misses apply only to EDF and RMS.
* Aging promotions and queue demotions apply only to MLFQ.
* RMS needs periodic tasks, so it is skipped for workloads with aperiodic tasks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .models import MLFQConfig, Metrics, Process, SimulationResult, Task
from .runner import run_edf, run_mlfq, run_rms
from .validation import ValidationError

NA = None  # marker for "not applicable / not available"


@dataclass(frozen=True)
class MetricSpec:
    key: str           # attribute name on Metrics
    label: str
    applies_to: str    # "all", "realtime" or "process"
    higher_is_better: Optional[bool]  # None = neither (used only for display)


METRIC_SPECS: tuple[MetricSpec, ...] = (
    MetricSpec("completed_jobs", "Completed jobs", "all", True),
    MetricSpec("avg_response", "Average response time", "all", False),
    MetricSpec("avg_waiting", "Average waiting time", "all", False),
    MetricSpec("avg_turnaround", "Average turnaround time", "all", False),
    MetricSpec("longest_wait", "Longest uninterrupted wait", "all", False),
    MetricSpec("cpu_utilization", "CPU utilization (%)", "all", True),
    MetricSpec("context_switches", "Context switches", "all", False),
    MetricSpec("deadline_misses", "Deadline misses", "realtime", False),
    MetricSpec("promotions", "Aging promotions", "process", None),
    MetricSpec("demotions", "Queue demotions", "process", None),
)


@dataclass(frozen=True)
class ComparisonReport:
    workload_kind: str
    horizon: Optional[int]
    results: dict[str, SimulationResult]          # algorithm -> result (only those that ran)
    skipped: dict[str, str]                       # algorithm -> reason it could not run
    metric_values: dict[str, dict[str, Optional[float]]]  # metric key -> algorithm -> value
    metric_labels: dict[str, str]
    findings: list[str] = field(default_factory=list)

    @property
    def algorithms(self) -> list[str]:
        return list(self.results.keys())


def _metric_value(metrics: Metrics, spec: MetricSpec) -> Optional[float]:
    return getattr(metrics, spec.key)


def _applicable(spec: MetricSpec, workload_kind: str) -> bool:
    return spec.applies_to == "all" or spec.applies_to == workload_kind


def _build_report(
    workload_kind: str,
    horizon: Optional[int],
    results: dict[str, SimulationResult],
    skipped: dict[str, str],
) -> ComparisonReport:
    metric_values: dict[str, dict[str, Optional[float]]] = {}
    labels: dict[str, str] = {}
    for spec in METRIC_SPECS:
        if not _applicable(spec, workload_kind):
            continue
        labels[spec.key] = spec.label
        metric_values[spec.key] = {
            name: _metric_value(result.metrics, spec) for name, result in results.items()
        }
    findings = _findings(workload_kind, results, skipped)
    return ComparisonReport(
        workload_kind=workload_kind,
        horizon=horizon,
        results=results,
        skipped=skipped,
        metric_values=metric_values,
        metric_labels=labels,
        findings=findings,
    )


def compare_realtime(
    tasks: list[Task],
    horizon: Optional[int] = None,
) -> ComparisonReport:
    """Run EDF and RMS on the same task set. RMS is skipped if a task is aperiodic."""
    results: dict[str, SimulationResult] = {}
    skipped: dict[str, str] = {}

    results["EDF"] = run_edf(tasks, horizon)
    try:
        results["RMS"] = run_rms(tasks, horizon)
    except ValidationError as exc:
        skipped["RMS"] = " ".join(exc.errors)

    used_horizon = results["EDF"].horizon
    return _build_report("realtime", used_horizon, results, skipped)


def compare_mlfq(
    processes: list[Process],
    quanta: tuple[int, ...],
    aging_threshold: Optional[int],
    promotion_levels: int = 1,
    horizon: Optional[int] = None,
) -> ComparisonReport:
    """Run MLFQ with and without aging on the same process set."""
    results: dict[str, SimulationResult] = {}
    skipped: dict[str, str] = {}

    no_aging = MLFQConfig(quanta=quanta, aging_threshold=None, promotion_levels=promotion_levels)
    results["MLFQ (no aging)"] = run_mlfq(processes, no_aging, horizon)

    if aging_threshold is None:
        skipped["MLFQ + aging"] = "Set an aging threshold in the MLFQ settings to compare with aging."
    else:
        with_aging = MLFQConfig(
            quanta=quanta,
            aging_threshold=aging_threshold,
            promotion_levels=promotion_levels,
        )
        results["MLFQ + aging"] = run_mlfq(processes, with_aging, horizon)

    used_horizon = results["MLFQ (no aging)"].horizon
    return _build_report("process", used_horizon, results, skipped)


def _findings(
    workload_kind: str,
    results: dict[str, SimulationResult],
    skipped: dict[str, str],
) -> list[str]:
    """Plain-language observations generated from the comparison table."""
    notes: list[str] = []
    names = list(results.keys())
    for name, reason in skipped.items():
        notes.append(f"{name} was not run: {reason}")
    if len(names) < 2:
        return notes

    metrics = {name: results[name].metrics for name in names}

    if workload_kind == "realtime":
        misses = {name: metrics[name].deadline_misses for name in names}
        if len(set(misses.values())) == 1:
            count = next(iter(misses.values()))
            if count == 0:
                notes.append("Every algorithm met all deadlines within the simulated window.")
            else:
                notes.append(f"Every algorithm missed {count} deadline(s) within the simulated window.")
        else:
            best = min(misses, key=misses.get)
            worst = max(misses, key=misses.get)
            notes.append(
                f"{best} missed fewer deadlines ({misses[best]}) than {worst} ({misses[worst]}) "
                "on this workload."
            )

    waits = {name: metrics[name].avg_waiting for name in names}
    if None not in waits.values() and len(set(waits.values())) > 1:
        best = min(waits, key=waits.get)
        notes.append(f"{best} has the lower average waiting time ({waits[best]}).")

    if workload_kind == "process":
        longest = {name: metrics[name].longest_wait for name in names}
        if None not in longest.values() and len(set(longest.values())) > 1:
            best = min(longest, key=longest.get)
            worst = max(longest, key=longest.get)
            notes.append(
                f"{best} limits the longest uninterrupted wait to {longest[best]} tick(s), "
                f"compared with {longest[worst]} under {worst}."
            )
        totals = {name: metrics[name].avg_waiting for name in names}
        if None not in totals.values() and len(set(totals.values())) == 1:
            notes.append(
                "Average waiting time is identical: aging changes when a process waits, "
                "not the total time it waits."
            )

    switches = {name: metrics[name].context_switches for name in names}
    if len(set(switches.values())) > 1:
        best = min(switches, key=switches.get)
        notes.append(f"{best} performs fewer context switches ({switches[best]}).")

    return notes
