"""Built-in example scenarios.

Each sample has a title, a plain-language description of what it demonstrates,
and its workload. The UI loads these into the editors with one click.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .models import MLFQConfig, Process, Task


@dataclass(frozen=True)
class RealtimeSample:
    key: str
    title: str
    demonstrates: str
    tasks: tuple[Task, ...]
    horizon: Optional[int] = None  # None = use the default horizon


@dataclass(frozen=True)
class MLFQSample:
    key: str
    title: str
    demonstrates: str
    processes: tuple[Process, ...]
    config: MLFQConfig
    horizon: Optional[int] = None


REALTIME_SAMPLES: tuple[RealtimeSample, ...] = (
    RealtimeSample(
        key="rt_schedulable",
        title="Schedulable periodic set (RMS bound passes)",
        demonstrates=(
            "Utilization is 0.65, below the RMS bound of 0.7798 for three tasks, so the "
            "set is guaranteed schedulable under RMS. Both EDF and RMS meet every deadline."
        ),
        tasks=(
            Task("T1", execution=1, period=4),
            Task("T2", execution=1, period=5),
            Task("T3", execution=2, period=10),
        ),
    ),
    RealtimeSample(
        key="rt_edf_wins",
        title="Deadline pressure: EDF succeeds where RMS misses",
        demonstrates=(
            "Utilization is 0.97, above the RMS bound, so the test is inconclusive. Simulating "
            "shows RMS finishing T2's first job at t=8, one tick after its deadline at t=7, while EDF meets every deadline. This is the "
            "classic case where dynamic priorities beat fixed priorities."
        ),
        tasks=(
            Task("T1", execution=2, period=5),
            Task("T2", execution=4, period=7),
        ),
    ),
    RealtimeSample(
        key="rt_overloaded",
        title="Overloaded set (U > 1)",
        demonstrates=(
            "Utilization is 1.35. No algorithm can meet every deadline, so misses appear under "
            "both EDF and RMS. Use it to see how the analysis reports overload."
        ),
        tasks=(
            Task("T1", execution=3, period=4),
            Task("T2", execution=3, period=5),
        ),
    ),
    RealtimeSample(
        key="rt_aperiodic",
        title="Aperiodic jobs with preemption (EDF)",
        demonstrates=(
            "Task B arrives at t=1 with a closer deadline than running task A, so EDF preempts "
            "A. A resumes once B completes. RMS cannot run this set because aperiodic tasks "
            "have no period."
        ),
        tasks=(
            Task("A", execution=4, deadline=10, release=0),
            Task("B", execution=2, deadline=4, release=1),
        ),
    ),
)


MLFQ_SAMPLES: tuple[MLFQSample, ...] = (
    MLFQSample(
        key="mlfq_mixed",
        title="Mixed interactive and CPU-bound processes",
        demonstrates=(
            "Short processes arriving while a long one runs finish quickly in the top queue, "
            "while the long process is demoted as it consumes its quanta."
        ),
        processes=(
            Process("P1", arrival=0, burst=8),
            Process("P2", arrival=2, burst=3),
            Process("P3", arrival=4, burst=1),
            Process("P4", arrival=5, burst=6),
        ),
        config=MLFQConfig(quanta=(2, 4, 8), aging_threshold=10, promotion_levels=1),
    ),
    MLFQSample(
        key="mlfq_demotion",
        title="Queue demotion",
        demonstrates=(
            "P1 is CPU-bound and uses its full 2-tick quantum, so it drops to queue 1. P2 "
            "arrives later at the top queue and runs first. Aging is disabled so the "
            "demotion is the only queue movement."
        ),
        processes=(
            Process("P1", arrival=0, burst=10),
            Process("P2", arrival=1, burst=2),
        ),
        config=MLFQConfig(quanta=(2, 4, 8), aging_threshold=None),
    ),
    MLFQSample(
        key="mlfq_starvation",
        title="Starvation and aging",
        demonstrates=(
            "A steady stream of short processes keeps the top queue busy. Without aging the "
            "long process L waits for six uninterrupted ticks. With aging enabled (threshold 3) "
            "it is promoted and never waits more than three. Compare the two in the Comparison Lab."
        ),
        processes=(
            Process("L", arrival=0, burst=4),
            Process("S1", arrival=1, burst=1),
            Process("S2", arrival=2, burst=1),
            Process("S3", arrival=3, burst=1),
            Process("S4", arrival=4, burst=1),
            Process("S5", arrival=5, burst=1),
            Process("S6", arrival=6, burst=1),
        ),
        config=MLFQConfig(quanta=(1, 4), aging_threshold=3, promotion_levels=1),
    ),
)


def realtime_sample(key: str) -> RealtimeSample:
    for sample in REALTIME_SAMPLES:
        if sample.key == key:
            return sample
    raise KeyError(f"Unknown real-time sample: {key}")


def mlfq_sample(key: str) -> MLFQSample:
    for sample in MLFQ_SAMPLES:
        if sample.key == key:
            return sample
    raise KeyError(f"Unknown MLFQ sample: {key}")
