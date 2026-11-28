"""Session-state helpers.

Streamlit reruns the script on every interaction, so anything that must survive
a click (simulators in progress, recent results, the workload shared between
pages) lives in ``st.session_state``. The keys are defined here so the pages
cannot drift apart.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from scheduler_lab.models import SimulationResult

RUN_HISTORY = "run_history"
MAX_HISTORY = 12

# Current valid workloads, written by the editors and read by the comparison lab.
RT_WORKLOAD = "rt_workload"      # (list[Task], horizon or None)
MLFQ_WORKLOAD = "mlfq_workload"  # (list[Process], MLFQConfig, horizon or None)


def init_state() -> None:
    """Set defaults the first time the app loads."""
    defaults: dict[str, Any] = {
        RUN_HISTORY: [],
        RT_WORKLOAD: None,
        MLFQ_WORKLOAD: None,
        "rt_base": None,
        "rt_version": 0,
        "mlfq_base": None,
        "mlfq_version": 0,
        # MLFQ control defaults live here (not on the widgets) because sample
        # loading also writes these keys.
        "mlfq_quanta": "2, 4, 8",
        "mlfq_aging": True,
        "mlfq_threshold": 10,
        "mlfq_promo": 1,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def remember_run(label: str, result: SimulationResult) -> None:
    """Keep the most recent runs so the Details page can inspect them."""
    history: list[tuple[str, SimulationResult]] = st.session_state[RUN_HISTORY]
    history.append((label, result))
    del history[:-MAX_HISTORY]


def run_history() -> list[tuple[str, SimulationResult]]:
    return list(st.session_state.get(RUN_HISTORY, []))


def bump(prefix: str) -> None:
    """Change an editor's widget key so it reloads its base data on the next run."""
    st.session_state[f"{prefix}_version"] = st.session_state.get(f"{prefix}_version", 0) + 1
