"""Rate Monotonic Scheduling (RMS).

RMS is a fixed-priority, preemptive policy for periodic tasks. The task with
the shortest period receives the highest priority. Priorities are assigned
once, before the simulation starts, by ``runner.run_rms``; the job's
``priority_rank`` holds the result (0 = highest priority).

Within one task, earlier jobs run first (FIFO by release), so jobs of the same
task never overtake each other.
"""

from __future__ import annotations

from typing import Optional

from ..models import Job
from .base import Policy


class RMSPolicy(Policy):
    name = "RMS"
    workload_kind = "realtime"
    uses_deadlines = True

    def choose(
        self,
        ready: list[Job],
        now: int,
        current: Optional[Job],
    ) -> tuple[Optional[Job], str]:
        if not ready:
            return None, "CPU idle: no job is ready."

        ordered = sorted(ready, key=lambda j: (j.priority_rank, j.release, j.enqueue_seq))
        best = ordered[0]
        reason = (
            f"RMS selects {best.job_id}: task {best.task_name} has the shortest period "
            f"(T={best.period}) and therefore the highest fixed priority among "
            f"{len(ready)} ready job(s)."
        )
        if len(ordered) > 1:
            runner_up = ordered[1]
            if runner_up.task_name != best.task_name:
                reason += (
                    f" It outranks {runner_up.task_name} (T={runner_up.period})."
                )
        return best, reason
