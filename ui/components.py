"""Reusable interface components shared by the simulator screens."""

from __future__ import annotations

import time
from typing import Callable, Optional

import pandas as pd
import streamlit as st

from scheduler_lab.models import EventKind, Metrics, SimulationResult
from scheduler_lab.schedulability import (
    VERDICT_GUARANTEED,
    VERDICT_INCONCLUSIVE,
    VERDICT_NOT_APPLICABLE,
    VERDICT_OVERLOADED,
    SchedulabilityReport,
)
from scheduler_lab.simulator import Simulator
from scheduler_lab.validation import ValidationError

from .charts import gantt_figure
from .theme import pill

NA_TEXT = "N/A"
DASH = "—"


def fmt(value, digits: int = 2) -> str:
    """Display helper: None becomes N/A, floats get fixed decimals."""
    if value is None:
        return NA_TEXT
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


# ----------------------------------------------------------------- messages
def show_validation_errors(errors: list[str]) -> None:
    st.error("Please fix the following before running:")
    for message in errors:
        st.markdown(f"- {message}")


# ------------------------------------------------------------------ metrics
def metric_cards(metrics: Metrics) -> None:
    """Six headline numbers in two rows."""
    row1 = st.columns(3)
    row1[0].metric("Average waiting time", fmt(metrics.avg_waiting), help="Ticks ready but not running, averaged over completed jobs.")
    row1[1].metric("Average turnaround time", fmt(metrics.avg_turnaround), help="Completion minus release, averaged over completed jobs.")
    row1[2].metric("Average response time", fmt(metrics.avg_response), help="First CPU start minus release, averaged over started jobs.")

    row2 = st.columns(3)
    row2[0].metric("CPU utilization", f"{metrics.cpu_utilization:.1f}%", help="Busy ticks divided by the measured interval.")
    row2[1].metric("Context switches", str(metrics.context_switches), help="Dispatches of a different job than the previous one.")
    if metrics.deadline_misses is not None:
        row2[2].metric("Deadline misses", str(metrics.deadline_misses))
    else:
        row2[2].metric("Aging promotions", fmt(metrics.promotions))

    if metrics.deadline_misses is None:
        row3 = st.columns(3)
        row3[0].metric("Completed jobs", f"{metrics.completed_jobs} / {metrics.total_jobs}")
        row3[1].metric("Longest uninterrupted wait", fmt(metrics.longest_wait), help="Starvation indicator: the longest stretch a job spent ready but not running.")
        row3[2].metric("Queue demotions", fmt(metrics.demotions))
    else:
        row3 = st.columns(2)
        row3[0].metric("Completed jobs", f"{metrics.completed_jobs} / {metrics.total_jobs}")
        row3[1].metric("Longest uninterrupted wait", fmt(metrics.longest_wait), help="Starvation indicator: the longest stretch a job spent ready but not running.")


def status_banner(metrics: Metrics) -> None:
    """Traffic-light summary of deadline or starvation outcome."""
    if metrics.deadline_misses is None:
        if metrics.completed_jobs == metrics.total_jobs:
            st.success("All processes completed.")
        else:
            st.warning(f"{metrics.total_jobs - metrics.completed_jobs} process(es) did not finish in the horizon.")
        return
    if metrics.deadline_misses == 0:
        st.success("Every deadline within the simulated window was met.")
    else:
        st.error(f"{metrics.deadline_misses} deadline miss(es) recorded in the simulated window.")


def jobs_table(result: SimulationResult) -> pd.DataFrame:
    rows = []
    for job in result.jobs:
        rows.append(
            {
                "Job": job.job_id,
                "Task": job.task_name,
                "Release": job.release,
                "Execution": job.execution,
                "Deadline": DASH if job.absolute_deadline is None else job.absolute_deadline,
                "First CPU": DASH if job.start is None else job.start,
                "Completion": DASH if job.completion is None else job.completion,
                "Response": DASH if job.response_time is None else job.response_time,
                "Turnaround": DASH if job.turnaround_time is None else job.turnaround_time,
                "Waiting": job.waiting,
                "Longest wait": job.longest_wait,
                "Demotions": job.demotions,
                "Promotions": job.promotions,
                "Deadline status": job.deadline_status,
            }
        )
    return pd.DataFrame(rows)


def events_table(result: SimulationResult, kinds: Optional[set[EventKind]] = None) -> pd.DataFrame:
    rows = []
    for event in result.events:
        if kinds is not None and event.kind not in kinds:
            continue
        rows.append(
            {
                "Time": event.time,
                "Event": event.kind.value.replace("_", " "),
                "Job": event.job_id or DASH,
                "Explanation": event.message,
            }
        )
    return pd.DataFrame(rows, columns=["Time", "Event", "Job", "Explanation"])


def render_result(result: SimulationResult, *, title: str = "Results", key: str = "result") -> None:
    """Full results block: status, cards, Gantt, job table and notes."""
    st.subheader(title)
    if result.metrics is None:
        st.info("No metrics were produced.")
        return
    for note in result.notes:
        st.info(note)
    status_banner(result.metrics)
    metric_cards(result.metrics)

    st.markdown("#### Timeline")
    st.caption(
        f"Simulated window: t = 0 to {result.end_time}. Triangles mark releases; red crosses mark absolute deadlines."
        if result.workload_kind == "realtime"
        else f"Simulated window: t = 0 to {result.end_time}. Triangles mark arrivals; orange markers show demotions and teal diamonds show aging promotions."
    )
    st.plotly_chart(gantt_figure(result), use_container_width=True, key=f"{key}_gantt")

    st.markdown("#### Job results")
    st.dataframe(jobs_table(result), hide_index=True, use_container_width=True)


# ---------------------------------------------------------- schedulability
_VERDICT_TONE = {
    VERDICT_GUARANTEED: ("ok", st.success),
    VERDICT_INCONCLUSIVE: ("warn", st.warning),
    VERDICT_OVERLOADED: ("bad", st.error),
    VERDICT_NOT_APPLICABLE: ("info", st.info),
}


def render_schedulability(report: SchedulabilityReport) -> None:
    tone, banner = _VERDICT_TONE[report.verdict]
    st.markdown(pill(report.headline, tone), unsafe_allow_html=True)
    banner(report.explanation)

    cols = st.columns(4)
    cols[0].metric("Tasks (n)", report.task_count)
    cols[1].metric("Utilization U", f"{report.utilization:.4f}")
    cols[2].metric("RMS bound n(2^(1/n)-1)", f"{report.bound:.4f}")
    cols[3].metric("Hyperperiod", fmt(report.hyperperiod))

    with st.expander("Per-task utilization and assumptions"):
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Task": t.name,
                        "C": t.execution,
                        "T": fmt(t.period),
                        "C / T": round(t.utilization, 4) if t.period else DASH,
                    }
                    for t in report.per_task
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {"Assumption": a.label, "Holds": "Yes" if a.satisfied else "No", "Detail": a.detail}
                    for a in report.assumptions
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )


# ------------------------------------------------------------ MLFQ queues
def queue_columns(snapshot: dict, labels: list[str]) -> None:
    """Show each MLFQ queue as a column of job chips; the running job is highlighted."""
    running = snapshot.get("running")
    queues = snapshot.get("queues", [])
    if not queues:
        return
    cols = st.columns(len(queues))
    for level, (col, jobs) in enumerate(zip(cols, queues)):
        with col:
            with st.container(border=True):
                st.markdown(f"**{labels[level]}**")
                chips = []
                for job_id in jobs:
                    chips.append(f'<span class="lab-chip">{job_id}</span>')
                if not chips:
                    st.caption("empty")
                else:
                    st.markdown("".join(chips), unsafe_allow_html=True)
    if running is not None:
        st.markdown(
            f'Running now: <span class="lab-chip lab-chip-run">{running}</span>',
            unsafe_allow_html=True,
        )
    else:
        st.caption("CPU idle at this moment.")


# ---------------------------------------------------- step-by-step controls
def _toggle(key: str, value: bool) -> None:
    st.session_state[key] = value


def _reset_stepper(sim_key: str, play_key: str) -> None:
    """Discard the running step-by-step simulation and stop playback."""
    st.session_state.pop(sim_key, None)
    st.session_state[play_key] = False


def render_stepper(
    prefix: str,
    start: Callable[[], Simulator],
    *,
    queue_labels: Optional[list[str]] = None,
) -> None:
    """Interactive, tick-by-tick simulation with play, pause, step and speed controls.

    The simulator lives in session state under ``{prefix}_sim``. Play runs one tick
    per script rerun with a short delay, so pressing Pause (which triggers a rerun)
    stops playback immediately.
    """
    sim_key = f"{prefix}_sim"
    play_key = f"{prefix}_playing"
    st.session_state.setdefault(play_key, False)

    c1, c2, c3, c4, c5 = st.columns([1.3, 1, 1.2, 1, 1])
    if c1.button("Start / restart", key=f"{prefix}_start", use_container_width=True, type="primary"):
        try:
            st.session_state[sim_key] = start()
            st.session_state[play_key] = False
        except ValidationError as exc:
            show_validation_errors(exc.errors)
            st.session_state.pop(sim_key, None)
            return

    sim: Optional[Simulator] = st.session_state.get(sim_key)
    if sim is None:
        st.info("Press **Start / restart** to create a simulation from the current inputs.")
        return

    step_clicked = c2.button("Step (1 tick)", key=f"{prefix}_step", use_container_width=True, disabled=sim.finished)
    event_clicked = c3.button("Next event", key=f"{prefix}_event", use_container_width=True, disabled=sim.finished)
    if st.session_state[play_key]:
        c4.button("Pause", key=f"{prefix}_pause", use_container_width=True, on_click=_toggle, args=(play_key, False))
    else:
        c4.button("Play", key=f"{prefix}_play", use_container_width=True, disabled=sim.finished, on_click=_toggle, args=(play_key, True))
    c5.button("Reset", key=f"{prefix}_reset", use_container_width=True, on_click=_reset_stepper, args=(sim_key, play_key))

    speed = st.slider("Playback speed (ticks per second)", 1, 10, 3, key=f"{prefix}_speed")

    if step_clicked:
        sim.step()
    if event_clicked:
        sim.step_until_event()
    if st.session_state[play_key]:
        if sim.finished:
            st.session_state[play_key] = False
        else:
            sim.step()

    # ------------------------------------------------------------ display
    running = sim.running_job
    progress_value = min(sim.time / sim.horizon, 1.0) if sim.horizon else 1.0
    st.progress(progress_value, text=f"Clock t = {sim.time} of {sim.horizon}")

    info_cols = st.columns(3)
    info_cols[0].metric("Clock", f"t = {sim.time}")
    info_cols[1].metric("Running", running.job_id if running else "idle")
    info_cols[2].metric("State", "Finished" if sim.finished else ("Playing" if st.session_state[play_key] else "Paused"))

    decision_events = [e for e in sim.events if e.kind == EventKind.DISPATCH]
    if decision_events:
        st.info(f"Latest decision (t={decision_events[-1].time}): {decision_events[-1].message}")

    left, right = st.columns([1.4, 1])
    with left:
        st.markdown("**Ready jobs**")
        ready_rows = []
        for job in sim.ready_jobs:
            ready_rows.append(
                {
                    "Job": job.job_id,
                    "Status": "Running" if job is running else "Ready",
                    "Remaining": job.remaining,
                    "Deadline": DASH if job.absolute_deadline is None else job.absolute_deadline,
                    "Waiting (current)": job.gap,
                }
            )
        if ready_rows:
            st.dataframe(pd.DataFrame(ready_rows), hide_index=True, use_container_width=True)
        else:
            st.caption("No job is ready.")
    with right:
        st.markdown("**Upcoming arrivals**")
        upcoming = [
            {"Job": job.job_id, "Release": job.release, "Execution": job.execution}
            for job in sim.upcoming_jobs[:8]
        ]
        if upcoming:
            st.dataframe(pd.DataFrame(upcoming), hide_index=True, use_container_width=True)
        else:
            st.caption("No further releases.")

    if queue_labels:
        st.markdown("**Queue state at this moment**")
        snapshot = sim.policy.queue_snapshot(sim.ready_jobs, running) or {"running": None, "queues": []}
        queue_columns(snapshot, queue_labels)

    partial = sim.result()
    st.plotly_chart(gantt_figure(partial), use_container_width=True, key=f"{prefix}_gantt")

    with st.expander(f"Event log ({len(sim.events)} events so far)", expanded=False):
        log = events_table(partial)
        st.dataframe(log.iloc[::-1].head(200), hide_index=True, use_container_width=True)

    if st.session_state[play_key] and not sim.finished:
        time.sleep(1.0 / speed)
        st.rerun()
