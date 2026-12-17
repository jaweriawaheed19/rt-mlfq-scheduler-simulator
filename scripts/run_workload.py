#!/usr/bin/env python3
"""Run a scheduling workload from a JSON file without the web interface.

This helper uses the same simulation engine as the Streamlit application and
is used by the test suite and by ``make samples``.

Usage:
    python scripts/run_workload.py samples/input/rt_schedulable.json
    python scripts/run_workload.py samples/input/mlfq_mixed.json --out samples/output

The input file lists one or more algorithms. For EDF and RMS it contains a
``tasks`` list; for MLFQ it contains a ``processes`` list and an ``mlfq``
configuration. See samples/README.md for the format.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scheduler_lab.export import events_to_csv, jobs_to_csv, metrics_to_csv  # noqa: E402
from scheduler_lab.models import MLFQConfig, Process, SimulationResult, Task  # noqa: E402
from scheduler_lab.runner import run_edf, run_mlfq, run_rms  # noqa: E402
from scheduler_lab.validation import ValidationError  # noqa: E402


def load_workload(path: Path) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def run_workload(workload: dict, algorithm: str) -> SimulationResult:
    """Run one algorithm on a workload dictionary and return its result."""
    horizon: Optional[int] = workload.get("horizon")
    algorithm = algorithm.upper()
    if algorithm in ("EDF", "RMS"):
        tasks = [Task(**item) for item in workload["tasks"]]
        runner = run_edf if algorithm == "EDF" else run_rms
        return runner(tasks, horizon)
    if algorithm == "MLFQ":
        processes = [Process(**item) for item in workload["processes"]]
        settings = dict(workload["mlfq"])
        settings["quanta"] = tuple(settings["quanta"])
        return run_mlfq(processes, MLFQConfig(**settings), horizon)
    raise ValueError(f"Unknown algorithm: {algorithm}")


def write_outputs(result: SimulationResult, folder: Path, algorithm: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{algorithm}_metrics.csv").write_text(metrics_to_csv(result.metrics), encoding="utf-8")
    (folder / f"{algorithm}_jobs.csv").write_text(jobs_to_csv(result), encoding="utf-8")
    (folder / f"{algorithm}_events.csv").write_text(events_to_csv(result), encoding="utf-8")


def format_summary(name: str, algorithm: str, result: SimulationResult) -> str:
    m = result.metrics
    timeline = " ".join(f"[{i.start}-{i.end}:{i.job_id or 'idle'}]" for i in result.intervals)
    lines = [
        f"{name} / {algorithm}",
        f"  timeline : {timeline}",
        f"  jobs     : {m.completed_jobs}/{m.total_jobs} completed, end time {m.end_time}",
        f"  CPU util : {m.cpu_utilization:.1f}%  context switches: {m.context_switches}",
    ]
    if m.deadline_misses is not None:
        lines.append(f"  deadlines: {m.deadline_misses} missed")
    else:
        lines.append(f"  queues   : {m.promotions} promotions, {m.demotions} demotions")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run a scheduling workload from a JSON file.")
    parser.add_argument("workload", type=Path, help="path to a workload JSON file")
    parser.add_argument("--out", type=Path, default=None, help="folder for CSV output (one sub-folder per workload)")
    args = parser.parse_args(argv)

    workload = load_workload(args.workload)
    name = args.workload.stem
    for algorithm in workload["algorithms"]:
        try:
            result = run_workload(workload, algorithm)
        except ValidationError as error:
            print(f"{name} / {algorithm}\n  not run: {error}")
            continue
        print(format_summary(name, algorithm, result))
        if args.out is not None:
            write_outputs(result, args.out / name, algorithm)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
