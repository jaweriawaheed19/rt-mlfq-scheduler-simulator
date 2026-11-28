"""Simulation Details screen: event log, decision explanations and exports."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from scheduler_lab.export import events_to_csv, jobs_to_csv, metrics_to_csv
from scheduler_lab.models import EventKind
from ui.components import DASH, events_table, jobs_table
from ui.state import run_history
from ui.theme import page_header


def _intervals_frame(result) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Start": iv.start,
                "End": iv.end,
                "Length": iv.length,
                "Job": iv.job_id or "idle",
            }
            for iv in result.intervals
        ]
    )


def render() -> None:
    page_header(
        "Simulation Details",
        "Inspect any recorded run: the full event log, why each job was chosen, execution intervals, "
        "deadline status and queue transitions.",
        kicker="Explanations and exports",
    )

    history = run_history()
    if not history:
        st.info("No simulations have been run yet. Run one on the Real-Time, MLFQ or Comparison page, then return here.")
        return

    options = [f"{i + 1}. {label}" for i, (label, _) in enumerate(history)]
    choice = st.selectbox("Recorded run", options, index=len(options) - 1, key="details_run")
    index = options.index(choice)
    _, result = history[index]
    metrics = result.metrics

    st.markdown(
        f"**{result.algorithm}** · simulated window t = 0 to {result.end_time} · "
        f"{metrics.total_jobs} job(s) · {metrics.completed_jobs} completed"
    )

    d1, d2, d3 = st.columns(3)
    d1.download_button(
        "Download job table (CSV)",
        data=jobs_to_csv(result),
        file_name=f"jobs_run{index + 1}.csv",
        mime="text/csv",
        use_container_width=True,
    )
    d2.download_button(
        "Download event log (CSV)",
        data=events_to_csv(result),
        file_name=f"events_run{index + 1}.csv",
        mime="text/csv",
        use_container_width=True,
    )
    d3.download_button(
        "Download metrics (CSV)",
        data=metrics_to_csv(metrics),
        file_name=f"metrics_run{index + 1}.csv",
        mime="text/csv",
        use_container_width=True,
    )

    tab_log, tab_decisions, tab_intervals, tab_deadlines = st.tabs(
        ["Event log", "Decision explanations", "Execution intervals", "Deadlines and queues"]
    )

    with tab_log:
        all_kinds = [kind.value for kind in EventKind]
        chosen = st.multiselect(
            "Show event types",
            options=all_kinds,
            default=all_kinds,
            format_func=lambda v: v.replace("_", " "),
            key="details_kinds",
        )
        kinds = {EventKind(v) for v in chosen}
        if not kinds:
            st.caption("Select at least one event type.")
        else:
            st.dataframe(events_table(result, kinds), hide_index=True, use_container_width=True)

    with tab_decisions:
        st.caption(
            "Each row explains a decision. Dispatch rows say why the chosen job runs: the EDF deadline "
            "comparison, the RMS fixed priority, or the MLFQ queue choice. Preempt rows say what interrupted a job."
        )
        decision_kinds = {EventKind.DISPATCH, EventKind.PREEMPT, EventKind.DEMOTE, EventKind.PROMOTE}
        table = events_table(result, decision_kinds)
        if table.empty:
            st.caption("No decisions were recorded in this run.")
        else:
            st.dataframe(table, hide_index=True, use_container_width=True)

    with tab_intervals:
        st.caption("Each row is one contiguous span in which the CPU ran a single job (or was idle).")
        st.dataframe(_intervals_frame(result), hide_index=True, use_container_width=True)

    with tab_deadlines:
        if metrics.deadline_misses is not None:
            st.markdown("**Deadline status per job**")
            st.dataframe(
                jobs_table(result)[["Job", "Release", "Deadline", "Completion", "Deadline status"]],
                hide_index=True,
                use_container_width=True,
            )
        else:
            st.caption("This algorithm has no deadlines, so deadline status is not reported.")

        transitions = events_table(result, {EventKind.DEMOTE, EventKind.PROMOTE})
        st.markdown("**Queue transitions**")
        if transitions.empty:
            st.caption("No queue transitions occurred in this run.")
        else:
            st.dataframe(transitions, hide_index=True, use_container_width=True)
            st.caption(
                f"Demotions: {metrics.demotions if metrics.demotions is not None else DASH}  ·  "
                f"Promotions (aging): {metrics.promotions if metrics.promotions is not None else DASH}"
            )
