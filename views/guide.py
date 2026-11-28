"""Help and Algorithm Guide screen."""

from __future__ import annotations

import streamlit as st

from scheduler_lab.samples import MLFQ_SAMPLES, REALTIME_SAMPLES
from ui.theme import page_header

_EDF = """
**Earliest Deadline First (EDF)** is a dynamic-priority algorithm. At every decision point, the
ready job with the smallest absolute deadline runs. A job's absolute deadline is its release time
plus its relative deadline. When a newly released job has an earlier deadline than the running job,
the running job is preempted. On a tie the running job keeps the CPU, so no preemption happens.
EDF is optimal on one processor for independent preemptive jobs: if any algorithm can meet every
deadline, EDF can too.
"""

_RMS = """
**Rate Monotonic Scheduling (RMS)** is a fixed-priority algorithm for periodic tasks. The shorter
the period, the higher the priority. Priorities never change during a run. Each period, every task
releases a job whose deadline is the next release (classic model: deadline equals period).
Within one task, earlier jobs run first.

**Schedulability test.** Total utilization is U = sum of C/T over all tasks. The Liu and Layland
bound is n(2^(1/n) - 1). If U is at or below the bound, the set is guaranteed schedulable under RMS.
If U is above the bound, the test is inconclusive: many such sets are still schedulable, so run the
simulation to check. If U is greater than 1, the processor is overloaded.
"""

_MLFQ = """
**Multilevel Feedback Queue (MLFQ)** has several queues with different priorities. Queue 0 is the
highest priority. Each queue has its own time quantum: lower queues usually get longer quanta.

1. The CPU always serves the highest-priority non-empty queue.
2. A new process enters queue 0.
3. Processes in the same queue share the CPU round robin, in FIFO order.
4. A process keeps its allotment at a level even when it is preempted, so yielding early does not
   reset its quantum.
5. When a process uses its full quantum without finishing, it is demoted one queue down. In the
   bottom queue it rejoins the tail.
6. **Aging.** A process that waits ready-but-not-running for the aging threshold is promoted by the
   configured number of levels. Its wait counter and allotment reset.
"""

_METRICS = """
| Metric | Definition |
|---|---|
| Turnaround time | Completion time minus release time (completed jobs). |
| Waiting time | Time spent ready but not running: (end minus release) minus executed ticks. Includes time lost to preemption. |
| Response time | First CPU start minus release time. |
| Longest uninterrupted wait | The longest single stretch a job spent ready but not running. This is the starvation measure. |
| CPU utilization | Busy ticks divided by the simulated window, as a percentage. |
| Context switches | Dispatches of a job different from the previously dispatched job. Idle time in between still counts as one switch. |
| Deadline miss | A job completes after its absolute deadline, or is still unfinished when the simulation ends and its deadline has passed. A job whose deadline lies beyond the end of the run is *pending*, not missed. |
| Completed jobs | Jobs that finished within the simulated window. |
| Aging promotions, queue demotions | Counts of MLFQ queue movements. Shown as N/A for EDF and RMS. |

Averages use completed jobs (response time uses jobs that started). N/A means a metric does not
apply to the algorithm, and it is never compared.
"""

_ASSUMPTIONS = """
- The simulation models one CPU core. Time is measured in integer ticks.
- Tasks are CPU-bound. There is no I/O blocking.
- Preemption is free: context-switch overhead is zero.
- Real-time runs cover the whole horizon, so idle time is visible. Process (MLFQ) runs stop when
  the last process finishes.
- Ties are broken deterministically: earlier deadline, then earlier release, then earlier admission.
  EDF and RMS never preempt a running job on an equal priority or deadline.
- Jobs released at the same tick are admitted in a fixed order: RMS by period (shorter first), then
  declaration order. Under MLFQ, simultaneous arrivals join queue 0 in declaration order.
- For the RMS bound, deadlines are assumed to equal periods and tasks to be independent.
"""

_HOW_TO = """
- **Full run** computes the whole simulation and shows the timeline, metric cards and job table.
- **Step-by-step** creates a simulation you control. *Step* advances one tick. *Next event* advances
  to the next scheduling decision, release, completion, preemption, demotion or promotion.
  *Play* runs continuously at the chosen speed, and *Pause* stops it. Each algorithm keeps its own
  step-by-step session.
- Editing a task set does not change a step-by-step session that is already running. Press
  *Start / restart* to rebuild it from the current inputs.
- The **Comparison Laboratory** uses the workload you last entered on the Real-Time or MLFQ page.
- **Simulation Details** lists every recorded run, with CSV downloads.
"""

_LIMITS = """
- A single simulated CPU. Multicore scheduling, kernel integration and real hardware are out of scope.
- Constant execution times, no resource sharing and no context-switch cost.
- The horizon is capped at 5000 ticks. Long hyperperiods are truncated, and the app says so.
"""


def _scenarios() -> str:
    """Build the example-scenario list from the same data the simulator pages load."""
    lines = ["**Real-time scenarios** (Real-Time Scheduling page)", ""]
    for sample in REALTIME_SAMPLES:
        lines.append(f"- **{sample.title}.** {sample.demonstrates}")
    lines += ["", "**MLFQ scenarios** (MLFQ Simulator page)", ""]
    for sample in MLFQ_SAMPLES:
        lines.append(f"- **{sample.title}.** {sample.demonstrates}")
    lines += ["", "Each scenario can be loaded into its editor with one click, then edited freely."]
    return "\n".join(lines)


def render() -> None:
    page_header(
        "Help and Algorithm Guide",
        "Plain-language explanations of each algorithm, its assumptions, the metrics, and how to use the simulator.",
        kicker="Reference",
    )
    tabs = st.tabs(["EDF", "RMS and analysis", "MLFQ and aging", "Metrics", "Assumptions", "Using the app", "Example scenarios", "Limits"])
    with tabs[0]:
        st.markdown(_EDF)
    with tabs[1]:
        st.markdown(_RMS)
    with tabs[2]:
        st.markdown(_MLFQ)
    with tabs[3]:
        st.markdown(_METRICS)
    with tabs[4]:
        st.markdown(_ASSUMPTIONS)
    with tabs[5]:
        st.markdown(_HOW_TO)
    with tabs[6]:
        st.markdown(_scenarios())
    with tabs[7]:
        st.markdown(_LIMITS)
