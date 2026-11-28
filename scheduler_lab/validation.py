"""Validation of user input before any simulation starts.

Each ``validate_*`` function returns a list of human-readable error strings.
An empty list means the input is valid. The UI shows these messages next to
the form, and ``ensure_valid`` raises ``ValidationError`` for programmatic use.
"""

from __future__ import annotations

from typing import Iterable, Sequence

from .models import MLFQConfig, Process, Task

MAX_TASKS = 20
MAX_PROCESSES = 30
MAX_QUEUES = 6
MAX_QUANTUM = 100
MAX_AGING_THRESHOLD = 1000
MAX_HORIZON = 5000
MAX_TIME_VALUE = 100_000


class ValidationError(ValueError):
    """Raised when a workload or configuration is invalid."""

    def __init__(self, errors: Sequence[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def _check_int(value, label: str, minimum: int, errors: list[str]) -> bool:
    """Check that ``value`` is an integer >= ``minimum``. Returns True if valid."""
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(f"{label} must be a whole number.")
        return False
    if value < minimum:
        errors.append(f"{label} must be at least {minimum}.")
        return False
    if value > MAX_TIME_VALUE:
        errors.append(f"{label} must not exceed {MAX_TIME_VALUE}.")
        return False
    return True


def validate_horizon(horizon) -> list[str]:
    errors: list[str] = []
    if isinstance(horizon, bool) or not isinstance(horizon, int):
        return ["Simulation horizon must be a whole number."]
    if horizon < 1:
        errors.append("Simulation horizon must be at least 1 time unit.")
    if horizon > MAX_HORIZON:
        errors.append(f"Simulation horizon must not exceed {MAX_HORIZON} time units.")
    return errors


def validate_tasks(tasks: Iterable[Task]) -> list[str]:
    """Validate a real-time task set for EDF or RMS."""
    tasks = list(tasks)
    errors: list[str] = []

    if not tasks:
        return ["Add at least one task before running the simulation."]
    if len(tasks) > MAX_TASKS:
        errors.append(f"A task set may contain at most {MAX_TASKS} tasks.")

    seen: set[str] = set()
    for task in tasks:
        label = f"Task '{task.name}'" if task.name else "A task"
        if not task.name or not task.name.strip():
            errors.append("Every task needs a non-empty name.")
        elif task.name in seen:
            errors.append(f"Task name '{task.name}' is used more than once. Names must be unique.")
        seen.add(task.name)

        if not _check_int(task.execution, f"{label}: execution time", 1, errors):
            continue
        if task.period is not None:
            _check_int(task.period, f"{label}: period", 1, errors)
        if task.deadline is not None:
            _check_int(task.deadline, f"{label}: deadline", 1, errors)
        _check_int(task.release, f"{label}: release time", 0, errors)
        if task.instances is not None:
            _check_int(task.instances, f"{label}: instances", 1, errors)

        rel_deadline = task.relative_deadline
        if rel_deadline is None:
            errors.append(
                f"{label} is aperiodic, so it needs an explicit relative deadline."
            )
        elif rel_deadline < task.execution:
            errors.append(
                f"{label}: the relative deadline ({rel_deadline}) is shorter than the "
                f"execution time ({task.execution}), so it can never be met."
            )
    return errors


def validate_rms_tasks(tasks: Iterable[Task]) -> list[str]:
    """RMS needs periodic tasks. Aperiodic tasks have no period to rank by."""
    errors = validate_tasks(tasks)
    for task in tasks:
        if not task.is_periodic:
            errors.append(
                f"Task '{task.name}' has no period. RMS requires every task to be periodic."
            )
    return errors


def validate_processes(processes: Iterable[Process]) -> list[str]:
    """Validate the process list used by the MLFQ simulator."""
    processes = list(processes)
    errors: list[str] = []
    if not processes:
        return ["Add at least one process before running the simulation."]
    if len(processes) > MAX_PROCESSES:
        errors.append(f"At most {MAX_PROCESSES} processes are allowed.")

    seen: set[str] = set()
    for proc in processes:
        label = f"Process '{proc.name}'" if proc.name else "A process"
        if not proc.name or not proc.name.strip():
            errors.append("Every process needs a non-empty name.")
        elif proc.name in seen:
            errors.append(f"Process name '{proc.name}' is used more than once.")
        seen.add(proc.name)
        _check_int(proc.arrival, f"{label}: arrival time", 0, errors)
        _check_int(proc.burst, f"{label}: CPU burst", 1, errors)
    return errors


def validate_mlfq(config: MLFQConfig) -> list[str]:
    errors: list[str] = []
    if not 1 <= config.num_queues <= MAX_QUEUES:
        errors.append(f"The number of queues must be between 1 and {MAX_QUEUES}.")
    for i, quantum in enumerate(config.quanta):
        if isinstance(quantum, bool) or not isinstance(quantum, int) or not 1 <= quantum <= MAX_QUANTUM:
            errors.append(f"Quantum for queue {i} must be a whole number from 1 to {MAX_QUANTUM}.")
    if config.aging_threshold is not None:
        if not 1 <= config.aging_threshold <= MAX_AGING_THRESHOLD:
            errors.append(
                f"Aging threshold must be between 1 and {MAX_AGING_THRESHOLD} ticks, "
                "or disabled."
            )
    if config.promotion_levels < 1:
        errors.append("Aging must promote a process by at least one level.")
    return errors


def ensure_valid(errors: list[str]) -> None:
    """Raise ``ValidationError`` if the error list is not empty."""
    if errors:
        raise ValidationError(errors)
