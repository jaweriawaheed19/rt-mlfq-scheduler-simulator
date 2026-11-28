"""Export simulation results as CSV text for download or grading evidence."""

from __future__ import annotations

import csv
import io
from dataclasses import fields

from .models import Metrics, SimulationResult


def _to_csv(rows: list[dict]) -> str:
    buffer = io.StringIO()
    if not rows:
        return ""
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def jobs_to_csv(result: SimulationResult) -> str:
    """One row per job with timing, waiting and deadline status."""
    rows = []
    for job in result.jobs:
        rows.append(
            {
                "job": job.job_id,
                "task": job.task_name,
                "release": job.release,
                "execution": job.execution,
                "absolute_deadline": "" if job.absolute_deadline is None else job.absolute_deadline,
                "first_start": "" if job.start is None else job.start,
                "completion": "" if job.completion is None else job.completion,
                "response_time": "" if job.response_time is None else job.response_time,
                "turnaround_time": "" if job.turnaround_time is None else job.turnaround_time,
                "waiting_time": job.waiting,
                "longest_wait": job.longest_wait,
                "demotions": job.demotions,
                "promotions": job.promotions,
                "deadline_status": job.deadline_status,
            }
        )
    return _to_csv(rows)


def metrics_to_csv(metrics: Metrics) -> str:
    """A two-column metric/value table. N/A metrics are written as empty cells."""
    rows = []
    for f in fields(Metrics):
        value = getattr(metrics, f.name)
        rows.append({"metric": f.name, "value": "" if value is None else value})
    return _to_csv(rows)


def events_to_csv(result: SimulationResult) -> str:
    """The full event log in time order."""
    rows = [
        {
            "time": event.time,
            "event": event.kind.value,
            "job": "" if event.job_id is None else event.job_id,
            "message": event.message,
        }
        for event in result.events
    ]
    return _to_csv(rows)
