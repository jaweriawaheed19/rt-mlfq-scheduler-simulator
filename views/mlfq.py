"""MLFQ Simulator screen: queues, quanta, demotion and aging."""

from __future__ import annotations

import streamlit as st

from scheduler_lab.runner import create_mlfq_simulator, run_mlfq
from scheduler_lab.samples import MLFQ_SAMPLES, mlfq_sample
from scheduler_lab.validation import MAX_AGING_THRESHOLD, MAX_HORIZON, ValidationError
from scheduler_lab.workloads import default_process_horizon
from ui.components import queue_columns, render_result, render_stepper, show_validation_errors
from ui.forms import PROCESS_COLUMNS, build_mlfq_config, frame_to_processes, processes_to_frame
from ui.state import MLFQ_WORKLOAD, bump, remember_run
from ui.theme import page_header

DEFAULT_SAMPLE = MLFQ_SAMPLES[0].key


def _load_sample(key: str) -> None:
    """Button callback: load a sample's processes and its queue settings."""
    sample = mlfq_sample(key)
    cfg = sample.config
    st.session_state["mlfq_base"] = processes_to_frame(list(sample.processes))
    st.session_state["mlfq_quanta"] = ", ".join(str(q) for q in cfg.quanta)
    st.session_state["mlfq_aging"] = cfg.aging_enabled
    if cfg.aging_threshold is not None:
        st.session_state["mlfq_threshold"] = cfg.aging_threshold
    st.session_state["mlfq_promo"] = cfg.promotion_levels
    bump("mlfq")


def _ensure_base() -> None:
    if st.session_state.get("mlfq_base") is None:
        _load_sample(DEFAULT_SAMPLE)


def _process_editor():
    column_config = {
        "Name": st.column_config.TextColumn("Name", required=True, max_chars=12, help="Unique process identifier, for example P1."),
        "Arrival": st.column_config.NumberColumn("Arrival", min_value=0, step=1, format="%d", help="Time the process enters the system."),
        "CPU burst": st.column_config.NumberColumn("CPU burst", min_value=1, step=1, format="%d", help="Total CPU ticks the process needs."),
    }
    version = st.session_state.get("mlfq_version", 0)
    return st.data_editor(
        st.session_state["mlfq_base"],
        key=f"mlfq_editor_{version}",
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        column_config=column_config,
        column_order=PROCESS_COLUMNS,
    )


def _queue_controls():
    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    quanta_text = c1.text_input(
        "Time quantum per queue, top queue first",
        key="mlfq_quanta",
        help="A comma-separated list. Queue 0 is the highest priority. Example: 2, 4, 8.",
    )
    aging_on = c2.toggle("Aging enabled", key="mlfq_aging", help="Promote processes that wait too long.")
    threshold = c3.number_input(
        "Aging threshold (ticks)",
        min_value=1,
        max_value=MAX_AGING_THRESHOLD,
        step=1,
        key="mlfq_threshold",
        disabled=not aging_on,
        help="Ticks a process may wait ready-but-not-running before it is promoted.",
    )
    promotion = c4.number_input(
        "Levels promoted per aging event",
        min_value=1,
        max_value=5,
        step=1,
        key="mlfq_promo",
        disabled=not aging_on,
    )
    return quanta_text, aging_on, threshold, promotion


def _horizon_controls(default_horizon: int):
    c1, c2 = st.columns([1, 2])
    auto = c1.toggle("Automatic horizon", value=True, key="mlfq_auto_h")
    if auto:
        c2.caption(f"Automatic horizon: {default_horizon} time units. The run ends early once every process has finished.")
        return None
    return c2.number_input(
        "Simulation horizon (time units)",
        min_value=1,
        max_value=MAX_HORIZON,
        value=60,
        step=1,
        key="mlfq_horizon_value",
    )


def _queue_labels(config) -> list[str]:
    return [f"Queue {i} (quantum {q})" for i, q in enumerate(config.quanta)]


def _queue_explorer(result, labels: list[str]) -> None:
    """Inspect the queue state at any tick of a completed run."""
    times = sorted(result.queue_snapshots)
    if not times:
        return
    st.markdown("#### Queue state explorer")
    st.caption("Drag the slider to see which processes sat in each queue at a given tick.")
    if len(times) == 1:
        t = times[0]
    else:
        t = st.slider("Time t", min_value=times[0], max_value=times[-1], value=times[0], key="mlfq_inspect_t")
    snapshot = result.queue_snapshots.get(t, {"running": None, "queues": []})
    st.markdown(f"**At t = {t}**")
    queue_columns(snapshot, labels)


def render() -> None:
    page_header(
        "MLFQ Simulator",
        "A multilevel feedback queue with quantum-based demotion and aging-based promotion, "
        "shown tick by tick.",
        kicker="Simulator 2 of 2",
    )
    _ensure_base()

    with st.expander("Scheduler configuration", expanded=True):
        st.selectbox(
            "Sample scenario",
            [s.key for s in MLFQ_SAMPLES],
            format_func=lambda k: mlfq_sample(k).title,
            key="mlfq_sample_choice",
        )
        st.caption(mlfq_sample(st.session_state["mlfq_sample_choice"]).demonstrates)
        st.button(
            "Load sample",
            key="mlfq_load_sample",
            on_click=_load_sample,
            args=(st.session_state["mlfq_sample_choice"],),
        )
        quanta_text, aging_on, threshold, promotion = _queue_controls()

    with st.expander("Processes", expanded=True):
        edited = _process_editor()

    config, config_errors = build_mlfq_config(quanta_text, aging_on, int(threshold), int(promotion))
    processes, process_errors = frame_to_processes(edited)
    errors = config_errors + process_errors
    if errors:
        show_validation_errors(errors)
        return
    if not processes:
        st.warning("Add at least one process to the editor to run a simulation.")
        return

    default_h = default_process_horizon(processes)
    with st.expander("Simulation settings", expanded=False):
        horizon = _horizon_controls(default_h)

    st.session_state[MLFQ_WORKLOAD] = (processes, config, horizon)
    labels = _queue_labels(config)

    full_tab, step_tab = st.tabs(["Full run", "Step-by-step"])

    run_key = (tuple(processes), config, horizon)
    with full_tab:
        if st.button("Run MLFQ simulation", type="primary", key="mlfq_run"):
            try:
                result = run_mlfq(processes, config, horizon)
                st.session_state["mlfq_result"] = (run_key, result)
                remember_run(f"MLFQ ({len(processes)} processes)", result)
            except ValidationError as exc:
                show_validation_errors(exc.errors)
                st.session_state.pop("mlfq_result", None)
        stored = st.session_state.get("mlfq_result")
        if stored is None:
            st.caption("Run the simulation to see the queue timeline, metrics and job table.")
        elif stored[0] != run_key:
            st.info("The processes, queue settings or horizon have changed since the last run. Press the run button to update the results.")
        else:
            render_result(stored[1], title="MLFQ results", key="mlfq_full")
            _queue_explorer(stored[1], labels)

    with step_tab:
        st.caption("Advance one tick, one scheduling event, or play the simulation at a chosen speed.")
        render_stepper(
            prefix="mlfq",
            start=lambda: create_mlfq_simulator(processes, config, horizon),
            queue_labels=labels,
        )
