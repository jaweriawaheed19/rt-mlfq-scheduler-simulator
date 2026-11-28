"""Comparison Laboratory screen (extra feature 1)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from scheduler_lab.comparison import compare_mlfq, compare_realtime
from scheduler_lab.samples import MLFQ_SAMPLES, REALTIME_SAMPLES
from scheduler_lab.validation import MAX_AGING_THRESHOLD, ValidationError
from ui.charts import comparison_figure, gantt_figure
from ui.components import fmt, show_validation_errors
from ui.state import MLFQ_WORKLOAD, RT_WORKLOAD
from ui.theme import page_header

REALTIME_MODE = "Real-time tasks: EDF vs RMS"
MLFQ_MODE = "MLFQ processes: aging vs no aging"


def _realtime_workload():
    workload = st.session_state.get(RT_WORKLOAD)
    if workload is None:
        return list(REALTIME_SAMPLES[0].tasks), None, True
    tasks, horizon = workload
    return tasks, horizon, False


def _mlfq_workload():
    workload = st.session_state.get(MLFQ_WORKLOAD)
    if workload is None:
        sample = MLFQ_SAMPLES[0]
        return list(sample.processes), sample.config, None, True
    processes, config, horizon = workload
    return processes, config, horizon, False


def _metric_table(report) -> pd.DataFrame:
    rows = []
    for key, label in report.metric_labels.items():
        row = {"Metric": label}
        for name in report.algorithms:
            row[name] = fmt(report.metric_values[key][name])
        for name in report.skipped:
            row[name] = "Not run"
        rows.append(row)
    return pd.DataFrame(rows)


def _show_report(report) -> None:
    for name, reason in report.skipped.items():
        st.info(f"{name} was not run. {reason}")

    st.markdown("#### Side-by-side metrics")
    st.caption("N/A means the metric does not apply to that algorithm, so it is not compared.")
    st.dataframe(_metric_table(report), hide_index=True, use_container_width=True)

    if report.findings:
        st.markdown("#### What the comparison shows")
        for finding in report.findings:
            st.markdown(f"- {finding}")

    st.markdown("#### Charts")
    st.plotly_chart(comparison_figure(report), use_container_width=True, key="cmp_chart")

    st.markdown("#### Timelines")
    tabs = st.tabs(list(report.algorithms))
    for index, (tab, name) in enumerate(zip(tabs, report.algorithms)):
        with tab:
            st.plotly_chart(gantt_figure(report.results[name]), use_container_width=True, key=f"cmp_gantt_{index}")


def render() -> None:
    page_header(
        "Comparison Laboratory",
        "Run the same workload under compatible algorithms and compare the results side by side.",
        kicker="Extra feature 1",
    )

    mode = st.radio("Workload type", [REALTIME_MODE, MLFQ_MODE], horizontal=True, key="cmp_mode")

    if mode == REALTIME_MODE:
        tasks, horizon, using_sample = _realtime_workload()
        if using_sample:
            st.info("No task set has been entered yet, so the first sample scenario is used. Edit tasks on the Real-Time page to compare your own workload.")
        else:
            st.caption(f"Workload from the Real-Time page: {len(tasks)} task(s).")

        run_key = ("realtime", tuple(tasks), horizon)
        if st.button("Run comparison", type="primary", key="cmp_run_rt"):
            try:
                st.session_state["cmp_report"] = (run_key, compare_realtime(tasks, horizon))
            except ValidationError as exc:
                show_validation_errors(exc.errors)
                st.session_state.pop("cmp_report", None)
    else:
        processes, config, horizon, using_sample = _mlfq_workload()
        if using_sample:
            st.info("No process set has been entered yet, so the first sample scenario is used. Edit processes on the MLFQ page to compare your own workload.")
        else:
            st.caption(f"Workload from the MLFQ page: {len(processes)} process(es), quanta {list(config.quanta)}.")

        threshold = st.number_input(
            "Aging threshold for the aging variant (ticks)",
            min_value=1,
            max_value=MAX_AGING_THRESHOLD,
            value=3,
            step=1,
            key="cmp_threshold",
            help="The no-aging variant always runs with aging disabled. This value applies to the aging variant.",
        )
        run_key = ("process", tuple(processes), config.quanta, int(threshold), config.promotion_levels, horizon)
        if st.button("Run comparison", type="primary", key="cmp_run_mlfq"):
            try:
                report = compare_mlfq(
                    processes,
                    quanta=config.quanta,
                    aging_threshold=int(threshold),
                    promotion_levels=config.promotion_levels,
                    horizon=horizon,
                )
                st.session_state["cmp_report"] = (run_key, report)
            except ValidationError as exc:
                show_validation_errors(exc.errors)
                st.session_state.pop("cmp_report", None)

    stored = st.session_state.get("cmp_report")
    if stored is None or stored[0][0] != ("realtime" if mode == REALTIME_MODE else "process"):
        st.caption("Press Run comparison to generate the side-by-side results.")
        return
    if stored[0] != run_key:
        st.info("The workload or settings have changed since the last comparison. Press Run comparison to update the results.")
        return
    _show_report(stored[1])
