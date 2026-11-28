"""Abstract scheduling-policy interface.

A policy answers one question at every decision point: *which ready job should
the CPU run now, and why?* The simulation engine owns time, the event log and
the timeline, so policies stay small and easy to test on their own.

Terminology used in all policy modules:

* ``ready`` is the list of released, unfinished jobs. It includes the job that
  is currently running.
* ``current`` is the job that ran during the previous tick, or ``None``.
* The returned reason string is shown to the user as a scheduling-decision
  explanation (extra feature 3 in the project report).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable, Optional

from ..models import Event, Job


def contains(jobs: Iterable[Job], target: Optional[Job]) -> bool:
    """Identity-based membership test (two jobs are never confused by equal fields)."""
    if target is None:
        return False
    return any(job is target for job in jobs)


class Policy(ABC):
    """Base class for every scheduling algorithm in the simulator."""

    #: Human-readable algorithm name shown in the interface.
    name: str = "Policy"
    #: ``"realtime"`` for deadline-driven tasks, ``"process"`` for MLFQ processes.
    workload_kind: str = "realtime"
    #: Whether this policy tracks deadlines (deadline-miss metrics apply).
    uses_deadlines: bool = True

    @abstractmethod
    def choose(
        self,
        ready: list[Job],
        now: int,
        current: Optional[Job],
    ) -> tuple[Optional[Job], str]:
        """Return ``(job_to_run, explanation)``, or ``(None, explanation)`` if idle."""

    def on_admit(self, job: Job, now: int) -> None:
        """Called when a job is released. Default: nothing to do."""

    def on_preempt(self, job: Job, now: int) -> None:
        """Called when a still-ready running job is interrupted. Default: nothing to do."""

    def after_tick(
        self,
        ran: Optional[Job],
        completed: bool,
        others: list[Job],
        now: int,
    ) -> list[Event]:
        """Hook run after each tick. Returns any events it generated."""
        return []

    def queue_snapshot(self, ready: list[Job], running: Optional[Job]) -> Optional[dict]:
        """Queue-state view for MLFQ. Real-time policies return ``None``."""
        return None
