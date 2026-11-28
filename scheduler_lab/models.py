"""Core data structures for the RT-MLFQ Scheduler Lab.

The model separates three concepts:

* **Workload definitions** (``Task`` for real-time work, ``Process`` for MLFQ
  work) are immutable inputs entered by the user.
* **Jobs** (``Job``) are the runtime instances that the simulator mutates while
  it runs (one per release of a periodic task, or one per one-shot task or
  process).
* **Results** (``Interval``, ``Event``, ``JobResult``, ``Metrics``,
  ``SimulationResult``) are immutable records produced by the simulator and
  consumed by the metrics module and the user interface.

All times are integers in abstract, documented *time units* (one tick = one
unit). Using integers keeps every calculation exact and makes hand-checked
test cases possible.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class EventKind(str, Enum):
    """Categories of entries written to the simulation event log."""

    RELEASE = "release"              # a job becomes ready
    DISPATCH = "dispatch"            # the CPU starts running a job (decision point)
    PREEMPT = "preempt"              # a running job is interrupted by a higher-priority job
    COMPLETE = "complete"            # a job finishes its execution requirement
    DEADLINE_MISS = "deadline_miss"  # a job is late (completed or still unfinished past its deadline)
    DEMOTE = "demote"                # MLFQ: a job used its full quantum and moves down a queue
    PROMOTE = "promote"              # MLFQ: aging moves a long-waiting job up a queue
    IDLE = "idle"                    # the CPU has no ready job


# Events that represent a scheduling decision or a state change worth pausing on
# in step-by-step mode. DISPATCH is included because it is the decision itself.
SCHEDULING_EVENTS = frozenset(
    {
        EventKind.RELEASE,
        EventKind.DISPATCH,
        EventKind.PREEMPT,
        EventKind.COMPLETE,
        EventKind.DEADLINE_MISS,
        EventKind.DEMOTE,
        EventKind.PROMOTE,
    }
)


@dataclass(frozen=True)
class Task:
    """A real-time task definition.

    Attributes:
        name: Unique identifier such as ``"T1"``.
        execution: Worst-case execution time C (time units, >= 1).
        period: Period T. ``None`` means the task is aperiodic and releases a
            single job at ``release``.
        deadline: Relative deadline D. ``None`` means "use the default":
            the period for periodic tasks (the classic implicit-deadline model).
        release: Arrival time of the first job (phase / offset), >= 0.
        instances: For periodic tasks, the maximum number of jobs to release.
            ``None`` means "release as many as fit before the horizon".
    """

    name: str
    execution: int
    period: Optional[int] = None
    deadline: Optional[int] = None
    release: int = 0
    instances: Optional[int] = None

    @property
    def is_periodic(self) -> bool:
        return self.period is not None

    @property
    def relative_deadline(self) -> Optional[int]:
        """Effective relative deadline after applying the default rule."""
        if self.deadline is not None:
            return self.deadline
        return self.period

    @property
    def utilization(self) -> float:
        """Utilization C / T (only meaningful for periodic tasks)."""
        if self.period is None:
            return 0.0
        return self.execution / self.period


@dataclass(frozen=True)
class Process:
    """A CPU-bound process for the MLFQ simulator (no deadlines)."""

    name: str
    arrival: int
    burst: int


@dataclass(frozen=True)
class MLFQConfig:
    """Configuration of a multilevel feedback queue.

    Queue index 0 is the highest-priority queue. ``quanta[i]`` is the time
    quantum used at queue ``i``. A new process always enters queue 0.

    Attributes:
        quanta: Time quantum per queue, top queue first.
        aging_threshold: Ticks a process may wait ready-but-not-running before
            it is promoted. ``None`` disables aging.
        promotion_levels: How many queue levels one aging promotion moves up.
    """

    quanta: tuple[int, ...] = (2, 4, 8)
    aging_threshold: Optional[int] = None
    promotion_levels: int = 1

    @property
    def num_queues(self) -> int:
        return len(self.quanta)

    @property
    def aging_enabled(self) -> bool:
        return self.aging_threshold is not None


@dataclass
class Job:
    """A runtime job mutated by the simulator.

    ``job_id`` is unique (for example ``"T2#3"`` for the third release of
    task T2, or ``"P1"`` for a process). ``priority_rank`` is a fixed rank
    used by RMS (lower number = higher priority). The ``level``,
    ``allotment``, ``wait_ticks`` and ``enqueue_seq`` fields are used only by
    MLFQ.
    """

    job_id: str
    task_name: str
    index: int
    release: int
    execution: int
    remaining: int
    absolute_deadline: Optional[int]
    priority_rank: int = 0
    period: Optional[int] = None

    # MLFQ bookkeeping
    level: int = 0
    allotment: int = 0          # ticks used at the current level (Rule 4 accounting)
    wait_ticks: int = 0         # ticks spent ready but not running since last run/promotion
    gap: int = 0                # current uninterrupted wait (ready, not running)
    max_gap: int = 0            # longest uninterrupted wait seen so far (starvation indicator)
    enqueue_seq: int = 0        # FIFO position within the queue (lower = earlier)
    yield_pending: bool = False  # set when the quantum just expired

    # Result bookkeeping
    start: Optional[int] = None
    completion: Optional[int] = None
    executed: int = 0
    demotions: int = 0
    promotions: int = 0
    miss_reported: bool = False

    @property
    def finished(self) -> bool:
        return self.remaining <= 0


@dataclass(frozen=True)
class Interval:
    """A contiguous span during which the CPU ran one job (or was idle)."""

    start: int
    end: int
    job_id: Optional[str]     # None means idle
    task_name: Optional[str]  # None means idle

    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass(frozen=True)
class Event:
    """One entry of the simulation event log."""

    time: int
    kind: EventKind
    job_id: Optional[str]
    message: str


@dataclass(frozen=True)
class JobSummary:
    """Immutable per-job outcome produced at the end of a simulation.

    ``waiting`` is the ticks spent ready but not running, measured as
    (time in system) - (time executing). For unfinished jobs the time in system
    runs up to the end of the simulation.
    ``deadline_status`` is one of ``"met"``, ``"missed"``, ``"pending"``
    (unfinished, deadline after the end of the simulation) or ``"n/a"``
    (no deadline, as for MLFQ processes).
    """

    job_id: str
    task_name: str
    release: int
    execution: int
    absolute_deadline: Optional[int]
    start: Optional[int]
    completion: Optional[int]
    executed: int
    waiting: int
    longest_wait: int
    demotions: int
    promotions: int
    deadline_status: str

    @property
    def finished(self) -> bool:
        return self.completion is not None

    @property
    def response_time(self) -> Optional[int]:
        return None if self.start is None else self.start - self.release

    @property
    def turnaround_time(self) -> Optional[int]:
        return None if self.completion is None else self.completion - self.release


@dataclass(frozen=True)
class Metrics:
    """Aggregate performance figures for one simulation run.

    Averages are taken over *completed* jobs. ``None`` means the metric is not
    meaningful for the algorithm (shown as N/A in the interface).
    """

    algorithm: str
    end_time: int
    total_jobs: int
    completed_jobs: int
    avg_turnaround: Optional[float]
    avg_waiting: Optional[float]
    avg_response: Optional[float]
    max_waiting: Optional[int]      # largest total waiting time of any single job
    longest_wait: Optional[int]     # largest uninterrupted wait of any job (starvation)
    cpu_utilization: float          # percentage, 0-100
    busy_time: int
    idle_time: int
    context_switches: int
    deadline_misses: Optional[int]  # None for MLFQ (no deadlines)
    promotions: Optional[int]       # None for EDF / RMS
    demotions: Optional[int]        # None for EDF / RMS


@dataclass
class SimulationResult:
    """Everything produced by one simulation run.

    ``queue_snapshots`` is populated only for MLFQ. It maps a time ``t`` to a
    dict ``{"running": job_id or None, "queues": [[job_id, ...], ...]}`` that
    records the queue state at the start of tick ``t``.
    """

    algorithm: str
    workload_kind: str              # "realtime" or "process"
    horizon: int
    end_time: int
    intervals: list[Interval] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    jobs: list[JobSummary] = field(default_factory=list)
    metrics: Optional[Metrics] = None
    queue_snapshots: dict[int, dict] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
