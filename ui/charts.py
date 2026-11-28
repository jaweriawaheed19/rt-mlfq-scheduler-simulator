"""Plotly figures for timelines and algorithm comparisons."""

from __future__ import annotations

import math

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from scheduler_lab.comparison import ComparisonReport
from scheduler_lab.models import EventKind, SimulationResult

from .theme import DEADLINE_COLOR, IDLE_COLOR, TASK_COLORS

IDLE_LABEL = "CPU idle"


def _row_order(result: SimulationResult) -> list[str]:
    """One row per task, in first-release order, so tasks that never ran still appear."""
    rows: list[str] = []
    for job in result.jobs:
        if job.task_name not in rows:
            rows.append(job.task_name)
    for interval in result.intervals:
        if interval.task_name and interval.task_name not in rows:
            rows.append(interval.task_name)
    if any(interval.job_id is None for interval in result.intervals):
        rows.append(IDLE_LABEL)
    return rows


def _add_queue_moves(fig: go.Figure, result: SimulationResult) -> None:
    """Mark MLFQ demotions and aging promotions on the row of the affected process."""
    task_of = {job.job_id: job.task_name for job in result.jobs}
    moves = [
        (EventKind.DEMOTE, "Demotion (to a lower queue)", "triangle-down", "#E76F51"),
        (EventKind.PROMOTE, "Aging promotion (to a higher queue)", "diamond", "#2A9D8F"),
    ]
    for kind, label, symbol, color in moves:
        events = [e for e in result.events if e.kind == kind and e.job_id in task_of]
        if not events:
            continue
        fig.add_trace(
            go.Scatter(
                mode="markers",
                x=[e.time for e in events],
                y=[task_of[e.job_id] for e in events],
                name=label,
                marker=dict(symbol=symbol, size=11, color=color, line=dict(color="#ffffff", width=1)),
                text=[e.message for e in events],
                hovertemplate="%{text}<extra></extra>",
            )
        )


def gantt_figure(result: SimulationResult, *, show_markers: bool = True) -> go.Figure:
    """Timeline with one row per task (or process) and an idle row.

    Each bar is one contiguous execution interval. Hovering shows the job, the
    start and end times, and its length. When ``show_markers`` is set, release
    times are drawn as triangles and absolute deadlines as red crosses.
    """
    rows = _row_order(result)
    fig = go.Figure()
    color_of = {name: TASK_COLORS[i % len(TASK_COLORS)] for i, name in enumerate(rows)}

    for name in rows:
        if name == IDLE_LABEL:
            bars = [iv for iv in result.intervals if iv.job_id is None]
            color = IDLE_COLOR
        else:
            bars = [iv for iv in result.intervals if iv.task_name == name]
            color = color_of[name]
        if not bars:
            continue
        fig.add_trace(
            go.Bar(
                orientation="h",
                y=[name] * len(bars),
                x=[bar.length for bar in bars],
                base=[bar.start for bar in bars],
                name=name,
                marker=dict(color=color, line=dict(color="#ffffff", width=1)),
                text=[
                    f"{bar.job_id or 'idle'}: t={bar.start} to {bar.end} (length {bar.length})"
                    for bar in bars
                ],
                hovertemplate="%{text}<extra></extra>",
                width=0.55,
            )
        )

    if show_markers and result.jobs:
        releases = [(j.task_name, j.release, j.job_id) for j in result.jobs]
        fig.add_trace(
            go.Scatter(
                mode="markers",
                x=[r for _, r, _ in releases],
                y=[n for n, _, _ in releases],
                name="Release / arrival",
                marker=dict(symbol="triangle-up", size=10, color="#111827"),
                text=[f"{jid} released at t={r}" for _, r, jid in releases],
                hovertemplate="%{text}<extra></extra>",
            )
        )
        _add_queue_moves(fig, result)
        deadlines = [
            (j.task_name, j.absolute_deadline, j.job_id, j.deadline_status)
            for j in result.jobs
            if j.absolute_deadline is not None and j.absolute_deadline <= result.end_time
        ]
        if deadlines:
            fig.add_trace(
                go.Scatter(
                    mode="markers",
                    x=[d for _, d, _, _ in deadlines],
                    y=[n for n, _, _, _ in deadlines],
                    name="Absolute deadline",
                    marker=dict(symbol="x", size=11, color=DEADLINE_COLOR, line=dict(width=2)),
                    text=[f"{jid} deadline t={d} ({status})" for _, d, jid, status in deadlines],
                    hovertemplate="%{text}<extra></extra>",
                )
            )

    height = max(260, 90 + 52 * len(rows))
    fig.update_layout(
        barmode="overlay",
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis=dict(
            title="Time (ticks)",
            range=[0, max(result.end_time, 1)],
            dtick=max(1, math.ceil(max(result.end_time, 1) / 25)),
            gridcolor="rgba(128,128,128,0.2)",
        ),
        yaxis=dict(
            categoryorder="array",
            categoryarray=rows,
            autorange="reversed",
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def comparison_figure(report: ComparisonReport) -> go.Figure:
    """Grouped bars for every metric that applies to the workload."""
    metrics = [
        key
        for key, values in report.metric_values.items()
        if any(v is not None for v in values.values())
    ]
    if not metrics:
        return go.Figure()

    cols = 3
    rows = math.ceil(len(metrics) / cols)
    fig = make_subplots(
        rows=rows,
        cols=cols,
        subplot_titles=[report.metric_labels[m] for m in metrics],
        vertical_spacing=0.18,
        horizontal_spacing=0.08,
    )
    algorithms = report.algorithms
    for index, key in enumerate(metrics):
        r, c = divmod(index, cols)
        values = report.metric_values[key]
        xs, ys, colors = [], [], []
        for i, name in enumerate(algorithms):
            value = values.get(name)
            if value is None:
                continue
            xs.append(name)
            ys.append(value)
            colors.append(TASK_COLORS[i % len(TASK_COLORS)])
        fig.add_trace(
            go.Bar(
                x=xs,
                y=ys,
                marker_color=colors,
                text=[f"{y:g}" for y in ys],
                textposition="outside",
                showlegend=False,
                hovertemplate="%{x}: %{y}<extra></extra>",
            ),
            row=r + 1,
            col=c + 1,
        )
    fig.update_layout(
        height=max(300, 300 * rows),
        margin=dict(l=10, r=10, t=60, b=10),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.2)")
    return fig
