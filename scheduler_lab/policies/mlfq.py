"""Multilevel Feedback Queue (MLFQ) with optional aging.

Rules implemented (queue 0 is the highest priority):

1. **Priority selection.** The CPU always serves the highest-priority
   non-empty queue.
2. **Placement.** A new process enters queue 0.
3. **Round robin inside a queue.** Processes in the same queue share the CPU
   in FIFO order. A process keeps the CPU until its quantum for that queue is
   used up, unless a process in a higher queue becomes ready.
4. **Allotment accounting.** A process accumulates ticks used at its current
   level. Giving up the CPU early (preemption) does *not* reset this count, so
   a process cannot game the scheduler by yielding just before its quantum
   expires.
5. **Demotion.** When the allotment for a level reaches that level's quantum
   and the process is unfinished, it moves to the next lower queue. A process
   in the bottom queue is re-queued at its tail with a fresh quantum.
6. **Aging (starvation prevention).** A process that waits ready-but-not-running
   for ``aging_threshold`` ticks is promoted by ``promotion_levels`` queues and
   joins the tail of its new queue. Promotion resets its wait counter and its
   allotment.

Queue order is recorded as ``Job.enqueue_seq``: a smaller value means the job
joined its queue earlier. Joining the tail assigns a new, larger value.
"""

from __future__ import annotations

from typing import Optional

from ..models import Event, EventKind, Job, MLFQConfig
from .base import Policy, contains


class MLFQPolicy(Policy):
    workload_kind = "process"
    uses_deadlines = False

    def __init__(self, config: MLFQConfig):
        self.config = config
        self._seq = 0
        self.name = "MLFQ + aging" if config.aging_enabled else "MLFQ (no aging)"

    # ------------------------------------------------------------------ helpers
    def _join_tail(self, job: Job) -> None:
        """Place ``job`` at the tail of its current queue."""
        self._seq += 1
        job.enqueue_seq = self._seq

    # ----------------------------------------------------------- policy hooks
    def on_admit(self, job: Job, now: int) -> None:
        job.level = 0
        job.allotment = 0
        job.wait_ticks = 0
        job.yield_pending = False
        self._join_tail(job)

    def choose(
        self,
        ready: list[Job],
        now: int,
        current: Optional[Job],
    ) -> tuple[Optional[Job], str]:
        if not ready:
            return None, "CPU idle: every queue is empty."

        top = min(job.level for job in ready)
        quantum = self.config.quanta[top]

        # Keep the running job only if it is still in the highest non-empty
        # queue and has not just used up its quantum.
        if (
            contains(ready, current)
            and not current.yield_pending
            and current.level == top
        ):
            left = quantum - current.allotment
            current.yield_pending = False
            return current, (
                f"MLFQ keeps {current.job_id} in queue {top}: it still has {left} of its "
                f"{quantum} tick quantum, and no higher queue has work."
            )

        candidates = [job for job in ready if job.level == top]
        best = min(candidates, key=lambda job: job.enqueue_seq)
        best.yield_pending = False

        others_in_queue = len(candidates) - 1
        reason = (
            f"MLFQ selects {best.job_id} from queue {top}, the highest non-empty queue, "
            f"because it is at the head of that queue's FIFO list"
        )
        if others_in_queue > 0:
            reason += f" ({others_in_queue} other job(s) wait behind it)."
        else:
            reason += "."
        return best, reason

    def on_preempt(self, job: Job, now: int) -> None:
        # A preempted process keeps its level and allotment, but it goes to the
        # tail of its queue so that equal-priority peers get their turn.
        self._join_tail(job)

    def after_tick(
        self,
        ran: Optional[Job],
        completed: bool,
        others: list[Job],
        now: int,
    ) -> list[Event]:
        events: list[Event] = []

        # --- quantum accounting and demotion for the process that just ran
        if ran is not None and not completed:
            ran.allotment += 1
            ran.wait_ticks = 0
            quantum = self.config.quanta[ran.level]
            if ran.allotment >= quantum:
                ran.yield_pending = True
                ran.allotment = 0
                if ran.level < self.config.num_queues - 1:
                    old_level = ran.level
                    ran.level += 1
                    ran.demotions += 1
                    events.append(
                        Event(
                            now,
                            EventKind.DEMOTE,
                            ran.job_id,
                            f"{ran.job_id} used its full {quantum}-tick quantum at queue "
                            f"{old_level}, so it is demoted to queue {ran.level}.",
                        )
                    )
                else:
                    events.append(
                        Event(
                            now,
                            EventKind.DEMOTE,
                            ran.job_id,
                            f"{ran.job_id} used its full {quantum}-tick quantum in the bottom "
                            f"queue {ran.level}; it rejoins the tail with a fresh quantum.",
                        )
                    )
                self._join_tail(ran)

        # --- aging: every process that waited this tick gains a wait tick
        if self.config.aging_enabled:
            threshold = self.config.aging_threshold
            for job in others:
                job.wait_ticks += 1
                if job.wait_ticks >= threshold and job.level > 0:
                    old_level = job.level
                    job.level = max(0, job.level - self.config.promotion_levels)
                    job.promotions += 1
                    job.wait_ticks = 0
                    job.allotment = 0
                    self._join_tail(job)
                    events.append(
                        Event(
                            now,
                            EventKind.PROMOTE,
                            job.job_id,
                            f"Aging: {job.job_id} waited {threshold} ticks without the CPU, "
                            f"so it is promoted from queue {old_level} to queue {job.level}.",
                        )
                    )
        return events

    def queue_snapshot(self, ready: list[Job], running: Optional[Job]) -> dict:
        queues: list[list[str]] = [[] for _ in range(self.config.num_queues)]
        for job in sorted(ready, key=lambda j: j.enqueue_seq):
            if job is running:
                continue
            queues[job.level].append(job.job_id)
        return {
            "running": running.job_id if running is not None else None,
            "queues": queues,
        }
