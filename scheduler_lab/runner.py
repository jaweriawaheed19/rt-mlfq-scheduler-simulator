"""Public entry points for building and running simulations.

The UI and the tests both use this module. Each algorithm has two functions:

* ``create_*_simulator`` returns a ``Simulator`` ready for step-by-step control.
* ``run_*`` runs the simulation to completion and returns a ``SimulationResult``.

Every function validates its input first and raises ``ValidationError`` with a
list of readable messages when something is wrong.
"""

from __future__ import annotations

from typing import Optional

from .models import MLFQConfig, Process, SimulationResult, Task
from .policies import EDFPolicy, MLFQPolicy, RMSPolicy
from .simulator import Simulator
from .validation import (
    ensure_valid,
    validate_horizon,
    validate_mlfq,
    validate_processes,
    validate_rms_tasks,
    validate_tasks,
)
from .workloads import (
    build_process_jobs,
    build_realtime_jobs,
    default_process_horizon,
    default_realtime_horizon,
    rms_priority_ranks,
)


def create_edf_simulator(tasks: list[Task], horizon: Optional[int] = None) -> Simulator:
    """Validate the task set and build an EDF simulator."""
    ensure_valid(validate_tasks(tasks))
    notes: list[str] = []
    if horizon is None:
        horizon, notes = default_realtime_horizon(tasks)
    ensure_valid(validate_horizon(horizon))
    jobs = build_realtime_jobs(tasks, horizon)
    return Simulator(jobs, EDFPolicy(), horizon, workload_kind="realtime", notes=notes)


def create_rms_simulator(tasks: list[Task], horizon: Optional[int] = None) -> Simulator:
    """Validate the task set (periodic tasks only) and build an RMS simulator."""
    ensure_valid(validate_rms_tasks(tasks))
    notes: list[str] = []
    if horizon is None:
        horizon, notes = default_realtime_horizon(tasks)
    ensure_valid(validate_horizon(horizon))
    ranks = rms_priority_ranks(tasks)
    jobs = build_realtime_jobs(tasks, horizon, priority_ranks=ranks)
    return Simulator(jobs, RMSPolicy(), horizon, workload_kind="realtime", notes=notes)


def create_mlfq_simulator(
    processes: list[Process],
    config: MLFQConfig,
    horizon: Optional[int] = None,
) -> Simulator:
    """Validate the processes and MLFQ configuration and build a simulator."""
    ensure_valid(validate_processes(processes) + validate_mlfq(config))
    notes: list[str] = []
    if horizon is None:
        horizon = default_process_horizon(processes)
    ensure_valid(validate_horizon(horizon))
    jobs = build_process_jobs(processes)
    return Simulator(
        jobs,
        MLFQPolicy(config),
        horizon,
        workload_kind="process",
        notes=notes,
        stop_when_complete=True,
    )


def run_edf(tasks: list[Task], horizon: Optional[int] = None) -> SimulationResult:
    return create_edf_simulator(tasks, horizon).run_to_end()


def run_rms(tasks: list[Task], horizon: Optional[int] = None) -> SimulationResult:
    return create_rms_simulator(tasks, horizon).run_to_end()


def run_mlfq(
    processes: list[Process],
    config: MLFQConfig,
    horizon: Optional[int] = None,
) -> SimulationResult:
    return create_mlfq_simulator(processes, config, horizon).run_to_end()
