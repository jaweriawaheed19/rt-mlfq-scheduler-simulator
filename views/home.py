"""Home dashboard: introduction, navigation guidance, recent runs and feature coverage."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ui.components import fmt
from ui.state import run_history
from ui.theme import page_header

_COVERAGE = [
    ("EDF with preemption and deadline tracking", "Real-Time Scheduling, algorithm EDF"),
    ("RMS with periodic releases and fixed priorities", "Real-Time Scheduling, algorithm RMS"),
    ("RMS utilization test and sufficient bound", "Real-Time Scheduling, RMS schedulability analysis"),
    ("Task configuration: create, edit, delete, reset, samples", "Real-Time Scheduling, Task set panel"),
    ("MLFQ queues, quanta, demotion and FIFO round robin", "MLFQ Simulator, Scheduler configuration"),
    ("Aging with configurable threshold and promotion levels", "MLFQ Simulator, aging controls"),
    ("Gantt timeline with idle intervals and labels", "All simulators, Timeline section"),
    ("Metrics: waiting, turnaround, response, utilization, switches, misses", "Metric cards and Job results"),
    ("Simulation controls: step, next event, play, pause, speed, reset", "Step-by-step tab"),
    ("Queue-state view", "MLFQ Simulator, Queue state explorer and step-by-step"),
    ("Sample scenarios", "Sample scenario selector on each simulator"),
    ("Extra 1: Algorithm comparison laboratory", "Comparison Laboratory"),
    ("Extra 2: Step-by-step interactive simulation", "Step-by-step tab on each simulator"),
    ("Extra 3: Scheduling decision explanations", "Simulation Details, Decision explanations, and the event log"),
    ("Own feature: CSV export of jobs, events and metrics", "Simulation Details, download buttons"),
]


def render() -> None:
    page_header(
        "RT-MLFQ Scheduler Lab",
        "An interactive simulator for real-time scheduling (EDF and Rate Monotonic) and for multilevel "
        "feedback queues with aging. Enter a workload, run it, and see each scheduling decision.",
        kicker="Operating Systems · Semester Project",
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container(border=True):
            st.markdown("#### Real-Time Scheduling")
            st.markdown("EDF and RMS on periodic or one-shot tasks, with the RMS utilization test and deadline checks.")
    with c2:
        with st.container(border=True):
            st.markdown("#### MLFQ Simulator")
            st.markdown("Queues, quanta, demotion and aging. A live view of which process sits in each queue.")
    with c3:
        with st.container(border=True):
            st.markdown("#### Comparison Laboratory")
            st.markdown("Run the same workload under compatible algorithms. Inapplicable metrics show as N/A.")

    st.markdown("### Quick start")
    st.markdown(
        "1. Open **Real-Time Scheduling** or **MLFQ Simulator** and choose a sample scenario.\n"
        "2. Press **Run** for the full timeline, or open **Step-by-step** to watch the decisions.\n"
        "3. Open **Comparison Laboratory** to see the algorithms side by side.\n"
        "4. Open **Simulation Details** for the event log, the reason behind each decision, and CSV downloads."
    )

    st.markdown("### Recent runs")
    history = run_history()
    if not history:
        st.caption("No runs yet in this session.")
    else:
        label, latest = history[-1]
        lm = latest.metrics
        st.markdown(f"Latest run: **{label}** ({latest.algorithm}, window t = 0 to {latest.end_time})")
        cards = st.columns(4)
        cards[0].metric("Average waiting time", fmt(lm.avg_waiting))
        cards[1].metric("CPU utilization", f"{lm.cpu_utilization:.1f}%")
        cards[2].metric("Context switches", str(lm.context_switches))
        if lm.deadline_misses is not None:
            cards[3].metric("Deadline misses", str(lm.deadline_misses))
        else:
            cards[3].metric("Aging promotions", fmt(lm.promotions))
        rows = []
        for label, result in reversed(history[-6:]):
            m = result.metrics
            rows.append(
                {
                    "Run": label,
                    "Algorithm": result.algorithm,
                    "Window": f"0 to {result.end_time}",
                    "Completed": f"{m.completed_jobs} / {m.total_jobs}",
                    "Avg waiting": "N/A" if m.avg_waiting is None else f"{m.avg_waiting:.2f}",
                    "CPU %": f"{m.cpu_utilization:.1f}",
                    "Deadline misses": "N/A" if m.deadline_misses is None else m.deadline_misses,
                }
            )
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    with st.expander("Feature coverage: where each requirement is implemented"):
        st.dataframe(
            pd.DataFrame(_COVERAGE, columns=["Requirement", "Where to find it"]),
            hide_index=True,
            use_container_width=True,
        )
