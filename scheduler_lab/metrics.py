"""Performance metrics computed from the simulation record.

Every metric is derived from the recorded job outcomes and execution
intervals, never estimated separately, so tables and charts always agree
(see the "metrics cross-check" test plan in the project report).

Conventions (also shown in the Help page):

* **Turnaround** = completion - release (completed jobs only).
* **Waiting** = (end - release) - executed, i.e. all ticks spent ready but not
  running. Preempted time counts as waiting. ``end`` is the completion time or,
  for an unfinished job, the end of the simulation.
* **Response** = first dispatch - release (every job that started).
* **Longest wait** = the longest uninterrupted stretch a job spent ready but not
  running. Total waiting is the same under any work-conserving order, so this
  is the figure that shows starvation and what aging fixes.
* **CPU utilization** = busy ticks / simulated ticks x 100, where the measured
  interval is ``[0, end_time)``. ``end_time`` is the horizon, or earlier if the
  run ended because every job had finished.
* **Context switches** = number of dispatches of a job that differs from the
  job dispatched most recently before it. Idle time between two dispatches of
  different jobs still counts as one switch. The first dispatch is not a switch.
* **Deadline miss** = a job that completes after its absolute deadline, or is
  still unfinished when the simulation ends and whose deadline has passed.
  A job whose deadline is later than the end of the run is "pending", not missed.
"""

from __future__ import annotations

from statistics import mean
from typing import Optional

from .models import Interval, Job, JobSummary, Metrics


def build_job_summary(job: Job, end_time: int, run_finished: bool) -> JobSummary:
    """Compute the final figures for one job at ``end_time``."""
    end = job.completion if job.completion is not None else end_time
    waiting = (end - job.release) - job.executed

    if job.absolute_deadline is None:
        status = "n/a"
    elif job.completion is not None:
        status = "missed" if job.completion > job.absolute_deadline else "met"
    elif job.absolute_deadline < end_time or (run_finished and job.absolute_deadline <= end_time):
        status = "missed"
    else:
        status = "pending"

    return JobSummary(
        job_id=job.job_id,
        task_name=job.task_name,
        release=job.release,
        execution=job.execution,
        absolute_deadline=job.absolute_deadline,
        start=job.start,
        completion=job.completion,
        executed=job.executed,
        waiting=waiting,
        longest_wait=job.max_gap,
        demotions=job.demotions,
        promotions=job.promotions,
        deadline_status=status,
    )


def compute_metrics(
    *,
    algorithm: str,
    summaries: list[JobSummary],
    intervals: list[Interval],
    end_time: int,
    context_switches: int,
    uses_deadlines: bool,
    is_mlfq: bool,
    promotions: int,
    demotions: int,
) -> Metrics:
    """Aggregate per-job figures into the metrics shown in the interface."""
    completed = [s for s in summaries if s.finished]
    started = [s for s in summaries if s.start is not None]

    busy = sum(iv.length for iv in intervals if iv.job_id is not None)
    utilization = (busy / end_time * 100.0) if end_time > 0 else 0.0

    max_waiting = max((s.waiting for s in summaries), default=None) if summaries else None
    longest_wait = max((s.longest_wait for s in summaries), default=None) if summaries else None

    return Metrics(
        algorithm=algorithm,
        end_time=end_time,
        total_jobs=len(summaries),
        completed_jobs=len(completed),
        avg_turnaround=_avg([s.turnaround_time for s in completed]),
        avg_waiting=_avg([s.waiting for s in completed]),
        avg_response=_avg([s.response_time for s in started]),
        max_waiting=max_waiting,
        longest_wait=longest_wait,
        cpu_utilization=round(utilization, 2),
        busy_time=busy,
        idle_time=max(end_time - busy, 0),
        context_switches=context_switches,
        deadline_misses=(
            sum(1 for s in summaries if s.deadline_status == "missed") if uses_deadlines else None
        ),
        promotions=promotions if is_mlfq else None,
        demotions=demotions if is_mlfq else None,
    )


def _avg(values: list[Optional[int]]) -> Optional[float]:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(mean(clean), 2)
