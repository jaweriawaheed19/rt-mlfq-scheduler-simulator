"""Earliest Deadline First (EDF).

EDF assigns priority dynamically: among ready jobs, the one with the smallest
absolute deadline runs. It is optimal for preemptive single-processor
scheduling of independent jobs. A newly released job with an earlier deadline
preempts the running job.

Tie-breaking (deterministic and documented):
1. Smaller absolute deadline wins.
2. Otherwise earlier release, then earlier admission, decides.

Because the ordering is a fixed key per job, a running job that already holds
the smallest key keeps the CPU when another job has the same deadline: a job
released later never sorts ahead of it. So a tie never causes preemption.
"""

from __future__ import annotations

from typing import Optional

from ..models import Job
from .base import Policy

_NO_DEADLINE = float("inf")


def _deadline(job: Job) -> float:
    return _NO_DEADLINE if job.absolute_deadline is None else job.absolute_deadline


class EDFPolicy(Policy):
    name = "EDF"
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

        ordered = sorted(ready, key=lambda j: (_deadline(j), j.release, j.enqueue_seq))
        best = ordered[0]

        deadline_text = _fmt(_deadline(best))
        if len(ordered) == 1:
            reason = f"EDF runs {best.job_id}, the only ready job (absolute deadline t={deadline_text})."
        else:
            runner_up = ordered[1]
            reason = (
                f"EDF selects {best.job_id}: its absolute deadline t={deadline_text} is the "
                f"earliest among {len(ready)} ready jobs (next is {runner_up.job_id} with "
                f"t={_fmt(_deadline(runner_up))})."
            )
        return best, reason


def _fmt(value: float) -> str:
    return "none" if value == _NO_DEADLINE else str(int(value))
