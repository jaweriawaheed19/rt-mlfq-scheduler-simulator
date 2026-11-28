"""Discrete, tick-based simulation engine.

The engine knows nothing about specific algorithms. It owns:

* the simulation clock (one tick = one time unit),
* job admission at release time,
* the decision loop that asks the policy which job runs,
* preemption and dispatch bookkeeping, context-switch counting,
* deadline-miss detection,
* the timeline (``Interval`` records) and the event log,
* the snapshot of the final ``SimulationResult``.

Because the engine advances one tick per ``step()`` call, the same code serves
full runs (``run_to_end``), the step-by-step view (``step``) and the
"advance to the next scheduling event" control (``step_until_event``).

Time convention: during tick ``t`` the CPU executes one job for the interval
``[t, t+1)``. A job that finishes its last unit during tick ``t`` has
``completion = t + 1``. Events happen at the time they are stated to occur.
"""

from __future__ import annotations

from typing import Optional

from .metrics import build_job_summary, compute_metrics
from .models import (
    SCHEDULING_EVENTS,
    Event,
    EventKind,
    Interval,
    Job,
    SimulationResult,
)
from .policies.base import Policy


class Simulator:
    """Runs one policy over a fixed set of jobs.

    Args:
        jobs: Every job that may be released during the run. Jobs released at or
            after ``horizon`` are excluded by the workload builders.
        policy: The scheduling policy that makes the decisions.
        horizon: Simulation horizon. The run stops at this time, or earlier if
            every job has finished.
        workload_kind: ``"realtime"`` or ``"process"``, copied into the result.
        notes: Free-text notes (for example, horizon capping) shown to the user.
    """

    def __init__(
        self,
        jobs: list[Job],
        policy: Policy,
        horizon: int,
        workload_kind: str,
        notes: Optional[list[str]] = None,
        stop_when_complete: bool = False,
    ):
        self.policy = policy
        self.horizon = horizon
        self.workload_kind = workload_kind
        self.notes = list(notes or [])
        # Real-time runs always cover the full horizon, so idle time and
        # utilization describe the window the user chose. Process runs may end
        # as soon as the last process finishes (there is nothing left to observe).
        self.stop_when_complete = stop_when_complete

        # Release order is deterministic: time, then fixed priority, then index.
        self._pending: list[Job] = sorted(
            jobs, key=lambda j: (j.release, j.priority_rank, j.index, j.job_id)
        )
        self._next_pending = 0
        self._ready: list[Job] = []
        self._current: Optional[Job] = None
        self._admitted: list[Job] = []
        self._admit_counter = 0

        self.time = 0
        self._events: list[Event] = []
        self._intervals: list[Interval] = []
        self._queue_snapshots: dict[int, dict] = {}
        self._last_dispatched: Optional[str] = None
        self._context_switches = 0
        self._was_idle = False
        self._finalized = False

    # ------------------------------------------------------------ public state
    @property
    def finished(self) -> bool:
        """True when the horizon is reached, or (for process runs) no job is left."""
        if self.time >= self.horizon:
            return True
        if self.stop_when_complete:
            return self._next_pending >= len(self._pending) and not self._ready
        return False

    @property
    def ready_jobs(self) -> list[Job]:
        """Ready jobs (including the running one) in queue/admission order."""
        return sorted(self._ready, key=lambda j: j.enqueue_seq)

    @property
    def running_job(self) -> Optional[Job]:
        return self._current

    @property
    def upcoming_jobs(self) -> list[Job]:
        """Jobs not yet released, in release order."""
        return self._pending[self._next_pending:]

    @property
    def events(self) -> list[Event]:
        return list(self._events)

    # ----------------------------------------------------------- simulation
    def step(self) -> list[Event]:
        """Advance the simulation by exactly one tick and return its new events."""
        if self.finished:
            self._finalize_if_done()
            return []

        t = self.time
        new_events: list[Event] = []

        # 1. Release jobs whose release time has arrived.
        while (
            self._next_pending < len(self._pending)
            and self._pending[self._next_pending].release <= t
        ):
            job = self._pending[self._next_pending]
            self._next_pending += 1
            self._admit(job, t, new_events)

        # 2. Ask the policy which job should run during this tick.
        chosen, reason = self.policy.choose(list(self._ready), t, self._current)

        # 3. Preemption and dispatch bookkeeping.
        if chosen is not self._current:
            previous = self._current
            if (
                previous is not None
                and not previous.finished
                and not previous.yield_pending
                and chosen is not None
            ):
                self.policy.on_preempt(previous, t)
                new_events.append(
                    Event(
                        t,
                        EventKind.PREEMPT,
                        previous.job_id,
                        f"{previous.job_id} is preempted by {chosen.job_id} at t={t}.",
                    )
                )
            self._current = chosen
            if chosen is not None:
                if chosen.start is None:
                    chosen.start = t
                if self._last_dispatched is not None and self._last_dispatched != chosen.job_id:
                    self._context_switches += 1
                self._last_dispatched = chosen.job_id
                new_events.append(Event(t, EventKind.DISPATCH, chosen.job_id, reason))

        if chosen is None and not self._was_idle:
            new_events.append(Event(t, EventKind.IDLE, None, f"CPU becomes idle at t={t}: no job is ready."))
        self._was_idle = chosen is None

        # Record the queue state seen by this tick's decision (MLFQ only).
        snapshot = self.policy.queue_snapshot(self._ready, chosen)
        if snapshot is not None:
            self._queue_snapshots[t] = snapshot

        # 4. Execute one tick.
        if chosen is None:
            self._record_interval(t, None)
            ran = None
        else:
            chosen.remaining -= 1
            chosen.executed += 1
            self._record_interval(t, chosen)
            ran = chosen

        self.time = t + 1

        # Uninterrupted-wait tracking: the running job resets, every other ready job grows.
        if ran is not None:
            ran.gap = 0
        for waiting_job in self._ready:
            if waiting_job is not ran:
                waiting_job.gap += 1
                waiting_job.max_gap = max(waiting_job.max_gap, waiting_job.gap)

        # 5. Completion.
        completed = False
        if ran is not None and ran.finished:
            completed = True
            ran.completion = t + 1
            self._ready = [j for j in self._ready if j is not ran]
            self._current = None
            new_events.append(
                Event(t + 1, EventKind.COMPLETE, ran.job_id, f"{ran.job_id} completes at t={t + 1}.")
            )
            if ran.absolute_deadline is not None and ran.completion > ran.absolute_deadline and not ran.miss_reported:
                ran.miss_reported = True
                new_events.append(
                    Event(
                        t + 1,
                        EventKind.DEADLINE_MISS,
                        ran.job_id,
                        f"{ran.job_id} completed at t={t + 1}, after its deadline t={ran.absolute_deadline}.",
                    )
                )

        # 6. Policy hook (MLFQ quantum accounting, demotion and aging).
        others = [j for j in self._ready if j is not ran]
        new_events.extend(self.policy.after_tick(ran, completed, others, t + 1))

        # 7. Deadline misses for jobs still unfinished past their deadline.
        for job in self._ready:
            if (
                job.absolute_deadline is not None
                and not job.miss_reported
                and t + 1 > job.absolute_deadline
            ):
                job.miss_reported = True
                new_events.append(
                    Event(
                        t + 1,
                        EventKind.DEADLINE_MISS,
                        job.job_id,
                        f"{job.job_id} is still unfinished at t={t + 1}, past its deadline "
                        f"t={job.absolute_deadline}.",
                    )
                )

        self._events.extend(new_events)
        self._finalize_if_done()
        return new_events

    def step_until_event(self) -> list[Event]:
        """Advance until the next scheduling event (decision, release, miss, etc.)."""
        collected: list[Event] = []
        while not self.finished:
            batch = self.step()
            collected.extend(batch)
            if any(event.kind in SCHEDULING_EVENTS for event in batch):
                break
        return collected

    def run_to_end(self) -> SimulationResult:
        """Run until the simulation finishes and return the final result."""
        while not self.finished:
            self.step()
        self._finalize_if_done()
        return self.result()

    # ------------------------------------------------------------- results
    def result(self) -> SimulationResult:
        """Snapshot the current state as a ``SimulationResult``.

        Calling this mid-run gives a partial result that is consistent with the
        ticks executed so far. The full result is produced after ``run_to_end``.
        """
        summaries = [build_job_summary(job, self.time, self.finished) for job in self._admitted]
        metrics = compute_metrics(
            algorithm=self.policy.name,
            summaries=summaries,
            intervals=self._intervals,
            end_time=self.time,
            context_switches=self._context_switches,
            uses_deadlines=self.policy.uses_deadlines,
            is_mlfq=self.workload_kind == "process",
            promotions=sum(job.promotions for job in self._admitted),
            demotions=sum(job.demotions for job in self._admitted),
        )
        return SimulationResult(
            algorithm=self.policy.name,
            workload_kind=self.workload_kind,
            horizon=self.horizon,
            end_time=self.time,
            intervals=list(self._intervals),
            events=list(self._events),
            jobs=summaries,
            metrics=metrics,
            queue_snapshots=dict(self._queue_snapshots),
            notes=list(self.notes),
        )

    # ------------------------------------------------------------- internals
    def _admit(self, job: Job, t: int, events: list[Event]) -> None:
        self._admit_counter += 1
        job.enqueue_seq = self._admit_counter
        self._ready.append(job)
        self._admitted.append(job)
        self.policy.on_admit(job, t)
        if job.absolute_deadline is None:
            detail = f"needs {job.execution} tick(s)"
        else:
            detail = f"needs {job.execution} tick(s), absolute deadline t={job.absolute_deadline}"
        events.append(
            Event(t, EventKind.RELEASE, job.job_id, f"{job.job_id} arrives at t={t} ({detail}).")
        )

    def _record_interval(self, t: int, job: Optional[Job]) -> None:
        job_id = job.job_id if job is not None else None
        task_name = job.task_name if job is not None else None
        if self._intervals:
            last = self._intervals[-1]
            if last.end == t and last.job_id == job_id:
                self._intervals[-1] = Interval(last.start, t + 1, job_id, task_name)
                return
        self._intervals.append(Interval(t, t + 1, job_id, task_name))

    def _finalize_if_done(self) -> None:
        """Once the run ends, unfinished jobs whose deadline is within the run are misses."""
        if self._finalized or not self.finished:
            return
        self._finalized = True
        for job in self._ready:
            if (
                job.absolute_deadline is not None
                and not job.miss_reported
                and job.absolute_deadline <= self.time
            ):
                job.miss_reported = True
                self._events.append(
                    Event(
                        self.time,
                        EventKind.DEADLINE_MISS,
                        job.job_id,
                        f"{job.job_id} was still unfinished when the simulation ended at "
                        f"t={self.time}, and its deadline t={job.absolute_deadline} had passed.",
                    )
                )
