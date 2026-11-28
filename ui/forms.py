"""Conversion between editor tables (pandas DataFrames) and workload objects.

This module deliberately does not import Streamlit, so the parsing rules can be
unit-tested on their own. The UI only displays what these functions return.
"""

from __future__ import annotations

import math
from typing import Any, Optional

import pandas as pd

from scheduler_lab.models import MLFQConfig, Process, Task

TASK_COLUMNS = ["Name", "Execution (C)", "Period (T)", "Deadline (D)", "Release"]
PROCESS_COLUMNS = ["Name", "Arrival", "CPU burst"]


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, float) and math.isnan(value):
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _as_int(value: Any, label: str, errors: list[str]) -> Optional[int]:
    """Return ``value`` as an int, or record an error and return None."""
    if _is_blank(value):
        return None
    if isinstance(value, bool):
        errors.append(f"{label} must be a whole number.")
        return None
    if isinstance(value, float):
        if not value.is_integer():
            errors.append(f"{label} must be a whole number, not {value}.")
            return None
        return int(value)
    if isinstance(value, int):
        return value
    text = str(value).strip()
    if text.lstrip("-").isdigit():
        return int(text)
    errors.append(f"{label} must be a whole number, not '{text}'.")
    return None


# ----------------------------------------------------------------- tasks
def tasks_to_frame(tasks: list[Task]) -> pd.DataFrame:
    rows = []
    for task in tasks:
        rows.append(
            {
                "Name": task.name,
                "Execution (C)": task.execution,
                "Period (T)": task.period,
                "Deadline (D)": task.deadline,
                "Release": task.release,
            }
        )
    return pd.DataFrame(rows, columns=TASK_COLUMNS).astype(object)


def frame_to_tasks(frame: pd.DataFrame) -> tuple[list[Task], list[str]]:
    """Parse the task editor. Fully blank rows are ignored."""
    tasks: list[Task] = []
    errors: list[str] = []
    for position, (_, row) in enumerate(frame.iterrows(), start=1):
        values = [row.get(column) for column in TASK_COLUMNS]
        if all(_is_blank(v) for v in values):
            continue
        name = "" if _is_blank(row.get("Name")) else str(row.get("Name")).strip()
        label = f"Row {position}" + (f" ({name})" if name else "")
        if not name:
            errors.append(f"{label}: give the task a name.")
            continue

        row_errors: list[str] = []
        execution = _as_int(row.get("Execution (C)"), f"{label}: execution time", row_errors)
        period = _as_int(row.get("Period (T)"), f"{label}: period", row_errors)
        deadline = _as_int(row.get("Deadline (D)"), f"{label}: deadline", row_errors)
        release = _as_int(row.get("Release"), f"{label}: release time", row_errors)
        errors.extend(row_errors)
        if row_errors:
            continue
        if execution is None:
            errors.append(f"{label}: execution time is required.")
            continue
        tasks.append(
            Task(
                name=name,
                execution=execution,
                period=period,
                deadline=deadline,
                release=0 if release is None else release,
            )
        )
    return tasks, errors


# -------------------------------------------------------------- processes
def processes_to_frame(processes: list[Process]) -> pd.DataFrame:
    rows = [
        {"Name": p.name, "Arrival": p.arrival, "CPU burst": p.burst} for p in processes
    ]
    return pd.DataFrame(rows, columns=PROCESS_COLUMNS).astype(object)


def frame_to_processes(frame: pd.DataFrame) -> tuple[list[Process], list[str]]:
    processes: list[Process] = []
    errors: list[str] = []
    for position, (_, row) in enumerate(frame.iterrows(), start=1):
        values = [row.get(column) for column in PROCESS_COLUMNS]
        if all(_is_blank(v) for v in values):
            continue
        name = "" if _is_blank(row.get("Name")) else str(row.get("Name")).strip()
        label = f"Row {position}" + (f" ({name})" if name else "")
        if not name:
            errors.append(f"{label}: give the process a name.")
            continue
        row_errors: list[str] = []
        arrival = _as_int(row.get("Arrival"), f"{label}: arrival time", row_errors)
        burst = _as_int(row.get("CPU burst"), f"{label}: CPU burst", row_errors)
        errors.extend(row_errors)
        if row_errors:
            continue
        if burst is None:
            errors.append(f"{label}: CPU burst is required.")
            continue
        processes.append(Process(name=name, arrival=0 if arrival is None else arrival, burst=burst))
    return processes, errors


def parse_quanta(text: str) -> tuple[Optional[tuple[int, ...]], list[str]]:
    """Parse a comma-separated list such as ``"2, 4, 8"`` into quantum values."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None, ["Enter at least one quantum, for example 2, 4, 8."]
    parts = [p.strip() for p in cleaned.split(",") if p.strip() != ""]
    values: list[int] = []
    errors: list[str] = []
    for part in parts:
        if part.lstrip("-").isdigit():
            values.append(int(part))
        else:
            errors.append(f"'{part}' is not a whole number in the quantum list.")
    if errors:
        return None, errors
    return tuple(values), []


def build_mlfq_config(
    quanta_text: str,
    aging_enabled: bool,
    aging_threshold: int,
    promotion_levels: int,
) -> tuple[Optional[MLFQConfig], list[str]]:
    quanta, errors = parse_quanta(quanta_text)
    if errors:
        return None, errors
    config = MLFQConfig(
        quanta=quanta,
        aging_threshold=aging_threshold if aging_enabled else None,
        promotion_levels=promotion_levels,
    )
    return config, []
