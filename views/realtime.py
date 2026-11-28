"""Real-Time Scheduling screen: EDF and RMS with the RMS schedulability test."""

from __future__ import annotations

import streamlit as st

from scheduler_lab.runner import create_edf_simulator, create_rms_simulator, run_edf, run_rms
from scheduler_lab.samples import REALTIME_SAMPLES, realtime_sample
from scheduler_lab.schedulability import analyse_rms
from scheduler_lab.validation import MAX_HORIZON, ValidationError
from scheduler_lab.workloads import default_realtime_horizon
from ui.components import render_result, render_schedulability, render_stepper, show_validation_errors
from ui.forms import TASK_COLUMNS, frame_to_tasks, tasks_to_frame
from ui.state import RT_WORKLOAD, bump, remember_run
from ui.theme import page_header

ALGORITHMS = ["EDF", "RMS"]
DEFAULT_SAMPLE = REALTIME_SAMPLES[0].key


def _load_sample(key: str) -> None:
    """Button callback: replace the task editor's contents with a sample."""
    sample = realtime_sample(key)
    st.session_state["rt_base"] = tasks_to_frame(list(sample.tasks))
    bump("rt")


def _ensure_base() -> None:
    if st.session_state.get("rt_base") is None:
        _load_sample(DEFAULT_SAMPLE)


def _task_editor():
    column_config = {
        "Name": st.column_config.TextColumn("Name", required=True, max_chars=12, help="Unique task identifier, for example T1."),
        "Execution (C)": st.column_config.NumberColumn("Execution (C)", min_value=1, step=1, format="%d", help="Worst-case execution time in ticks."),
        "Period (T)": st.column_config.NumberColumn("Period (T)", min_value=1, step=1, format="%d", help="Time between releases. Leave blank for an aperiodic (one-shot) task."),
        "Deadline (D)": st.column_config.NumberColumn("Deadline (D)", min_value=1, step=1, format="%d", help="Relative deadline. Blank means the period (periodic tasks)."),
        "Release": st.column_config.NumberColumn("Release", min_value=0, step=1, format="%d", help="Release time of the first job (phase)."),
    }
    version = st.session_state.get("rt_version", 0)
    return st.data_editor(
        st.session_state["rt_base"],
        key=f"rt_editor_{version}",
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        column_config=column_config,
        column_order=TASK_COLUMNS,
    )


def _horizon_controls(default_horizon):
    c1, c2 = st.columns([1, 2])
    auto = c1.toggle("Automatic horizon", value=True, key="rt_auto_h")
    if auto:
        if default_horizon is None:
            c2.caption("The automatic horizon is chosen once the tasks are valid.")
        else:
            c2.caption(
                f"Automatic horizon: {default_horizon} time units "
                "(one hyperperiod, plus the latest release)."
            )
        return None
    return c2.number_input(
        "Simulation horizon (time units)",
        min_value=1,
        max_value=MAX_HORIZON,
        value=40,
        step=1,
        key="rt_horizon_value",
    )


def render() -> None:
    page_header(
        "Real-Time Scheduling",
        "Earliest Deadline First and Rate Monotonic scheduling on a single simulated CPU, "
        "with the RMS utilization test and deadline tracking.",
        kicker="Simulator 1 of 2",
    )
    _ensure_base()

    algorithm = st.radio("Algorithm", ALGORITHMS, horizontal=True, key="rt_algorithm")
    if algorithm == "EDF":
        st.caption("EDF runs the ready job with the earliest absolute deadline and can preempt when an earlier deadline arrives.")
    else:
        st.caption("RMS gives every task a fixed priority by period (shorter period, higher priority). All tasks must be periodic.")

    with st.expander("Task set", expanded=True):
        st.selectbox(
            "Sample scenario",
            [s.key for s in REALTIME_SAMPLES],
            format_func=lambda k: realtime_sample(k).title,
            key="rt_sample_choice",
        )
        st.caption(realtime_sample(st.session_state["rt_sample_choice"]).demonstrates)
        b1, b2, _ = st.columns([1.3, 1, 3])
        b1.button(
            "Load sample into editor",
            key="rt_load_sample",
            use_container_width=True,
            on_click=_load_sample,
            args=(st.session_state["rt_sample_choice"],),
        )
        b2.button("Reset", key="rt_reset", use_container_width=True, on_click=_load_sample, args=(DEFAULT_SAMPLE,))
        edited = _task_editor()

    tasks, errors = frame_to_tasks(edited)
    if errors:
        show_validation_errors(errors)
        return
    if not tasks:
        st.warning("Add at least one task to the editor to run a simulation.")
        return

    default_h, horizon_notes = default_realtime_horizon(tasks)
    with st.expander("Simulation settings", expanded=True):
        horizon = _horizon_controls(default_h)
    for note in horizon_notes:
        st.info(note)

    st.session_state[RT_WORKLOAD] = (tasks, horizon)

    if any(t.is_periodic for t in tasks):
        with st.expander("RMS schedulability analysis", expanded=(algorithm == "RMS")):
            render_schedulability(analyse_rms(tasks))

    full_tab, step_tab = st.tabs(["Full run", "Step-by-step"])

    run_key = (algorithm, tuple(tasks), horizon)
    with full_tab:
        if st.button(f"Run {algorithm} simulation", type="primary", key="rt_run"):
            try:
                runner = run_edf if algorithm == "EDF" else run_rms
                result = runner(tasks, horizon)
                st.session_state["rt_result"] = (run_key, result)
                remember_run(f"{algorithm} ({len(tasks)} tasks)", result)
            except ValidationError as exc:
                show_validation_errors(exc.errors)
                st.session_state.pop("rt_result", None)
        stored = st.session_state.get("rt_result")
        if stored is None:
            st.caption("Run the simulation to see the timeline, metrics and job table.")
        elif stored[0] != run_key:
            st.info("The task set, horizon or algorithm has changed since the last run. Press the run button to update the results.")
        else:
            render_result(stored[1], title=f"{stored[1].algorithm} results", key="rt_full")

    with step_tab:
        st.caption(
            "Step through scheduling decisions one tick at a time. The simulation uses the task set "
            "shown when you press Start; press Start again after editing the tasks."
        )
        if algorithm == "EDF":
            start = lambda: create_edf_simulator(tasks, horizon)  # noqa: E731
        else:
            start = lambda: create_rms_simulator(tasks, horizon)  # noqa: E731
        render_stepper(prefix=f"rt_{algorithm.lower()}", start=start)
