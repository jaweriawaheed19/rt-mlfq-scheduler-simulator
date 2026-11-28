"""Turn user-level workload definitions into runtime jobs.

* A periodic task T with period P releases a job every P ticks starting at its
  release (phase) time, until the horizon or its ``instances`` limit is reached.
  Job k of task T is named ``T#k`` (1-based).
* An aperiodic task releases exactly one job at its release time.
* A process becomes one job named after the process.
"""

from __future__ import annotations

from math import gcd
from typing import Optional

from .models import Job, Process, Task
from .validation import MAX_HORIZON


def rms_priority_ranks(tasks: list[Task]) -> dict[str, int]:
    """Assign fixed RMS priorities: shorter period first, declared order breaks ties.

    Returns a mapping ``task name -> rank`` where 0 is the highest priority.
    Aperiodic tasks are ranked last; RMS validation rejects them anyway.
    """
    ordered = sorted(
        enumerate(tasks),
        key=lambda pair: (pair[1].period is None, pair[1].period or 0, pair[0]),
    )
    return {task.name: rank for rank, (_, task) in enumerate(ordered)}


def build_realtime_jobs(
    tasks: list[Task],
    horizon: int,
    priority_ranks: Optional[dict[str, int]] = None,
) -> list[Job]:
    """Expand a task set into every job released before ``horizon``."""
    jobs: list[Job] = []
    for declared_index, task in enumerate(tasks):
        rank = priority_ranks[task.name] if priority_ranks else declared_index
        rel_deadline = task.relative_deadline

        if not task.is_periodic:
            if task.release < horizon:
                jobs.append(
                    _make_rt_job(task, 1, task.release, rel_deadline, rank)
                )
            continue

        release = task.release
        k = 1
        while release < horizon:
            if task.instances is not None and k > task.instances:
                break
            jobs.append(_make_rt_job(task, k, release, rel_deadline, rank))
            release += task.period
            k += 1
    return jobs


def _make_rt_job(
    task: Task,
    k: int,
    release: int,
    rel_deadline: Optional[int],
    rank: int,
) -> Job:
    absolute_deadline = None if rel_deadline is None else release + rel_deadline
    return Job(
        job_id=f"{task.name}#{k}",
        task_name=task.name,
        index=k,
        release=release,
        execution=task.execution,
        remaining=task.execution,
        absolute_deadline=absolute_deadline,
        priority_rank=rank,
        period=task.period,
    )


def build_process_jobs(processes: list[Process]) -> list[Job]:
    """One job per MLFQ process. Processes have no deadlines."""
    jobs: list[Job] = []
    for declared_index, proc in enumerate(processes):
        jobs.append(
            Job(
                job_id=proc.name,
                task_name=proc.name,
                index=1,
                release=proc.arrival,
                execution=proc.burst,
                remaining=proc.burst,
                absolute_deadline=None,
                priority_rank=declared_index,
            )
        )
    return jobs


def hyperperiod(tasks: list[Task]) -> Optional[int]:
    """LCM of the periods of all periodic tasks, or ``None`` if none are periodic."""
    periods = [t.period for t in tasks if t.period is not None]
    if not periods:
        return None
    result = 1
    for p in periods:
        result = result * p // gcd(result, p)
    return result


def default_realtime_horizon(tasks: list[Task]) -> tuple[int, list[str]]:
    """Choose a horizon that covers one full hyperperiod where practical.

    Returns ``(horizon, notes)``. The horizon is capped at ``MAX_HORIZON``; the
    note explains when the cap applies so the user knows the run is partial.
    The task list must be non-empty (callers validate it first).
    """
    notes: list[str] = []
    periodic = [t for t in tasks if t.is_periodic]
    if periodic and len(periodic) == len(tasks):
        lcm = hyperperiod(tasks) or 1
        latest_release = max(t.release for t in tasks)
        wanted = lcm + latest_release
    else:
        wanted = max(t.release + (t.relative_deadline or t.execution) for t in tasks)
        for t in periodic:
            wanted = max(wanted, t.release + 2 * (t.period or 1))

    if wanted > MAX_HORIZON:
        notes.append(
            f"The horizon was capped at {MAX_HORIZON} time units; covering the full "
            f"pattern would need {wanted}. Results describe the simulated window only."
        )
        wanted = MAX_HORIZON
    return max(wanted, 1), notes


def default_process_horizon(processes: list[Process]) -> int:
    """Long enough that every process can finish even if the CPU never idles after the last arrival.

    The process list must be non-empty (callers validate it first).
    """
    total_work = sum(p.burst for p in processes)
    last_arrival = max(p.arrival for p in processes)
    return min(last_arrival + total_work + 1, MAX_HORIZON)
