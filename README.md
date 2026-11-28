<div align="center">

# OS Scheduler Lab

### An Interactive Real-Time and Multilevel Feedback Queue Scheduling Simulator

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Interactive%20UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Plotly](https://img.shields.io/badge/Plotly-Visualizations-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)](https://plotly.com/python/)

**Explore CPU scheduling, visualize execution timelines, compare algorithms, and understand scheduling decisions — one simulation at a time.**

[Getting Started](#-getting-started) · [Features](#-features) · [Architecture](#-project-architecture) · [Testing](#-testing)

</div>

---

## Overview

**OS Scheduler Lab** is an interactive CPU scheduling simulator developed as an Operating Systems semester project. It brings together two areas of CPU scheduling in one application:

- **Real-time scheduling:** Earliest Deadline First (EDF) and Rate Monotonic Scheduling (RMS), including RMS schedulability analysis.
- **Multilevel Feedback Queue scheduling:** Configurable MLFQ queues, time quanta, process demotion, and aging-based promotion.

The application lets users define workloads, run or step through simulations, inspect scheduling decisions, visualize CPU activity, and compare algorithm behaviour through metrics and charts.

The scheduling engine is separated from the Streamlit interface, making the core simulation logic independently testable.

## Features

### Scheduling algorithms

| Algorithm | What it demonstrates |
|---|---|
| **Earliest Deadline First (EDF)** | Dynamic priority scheduling based on the earliest absolute deadline, with preemption when an earlier-deadline job becomes ready. |
| **Rate Monotonic Scheduling (RMS)** | Fixed-priority scheduling in which tasks with shorter periods receive higher priority. |
| **Multilevel Feedback Queue (MLFQ)** | Multiple priority queues, configurable time quanta, FIFO round-robin service within each queue, and process demotion. |
| **MLFQ with Aging** | Promotes waiting processes to higher-priority queues after a configurable waiting threshold to help prevent starvation. |

### Analysis and visualization

- **RMS schedulability analysis** using processor utilization and the Liu–Layland utilization bound.
- **CPU Gantt charts** showing execution intervals, idle time, releases, and deadlines.
- **Scheduling metrics**, including waiting time, turnaround time, response time, longest uninterrupted wait, CPU utilization, context switches, completed jobs, deadline misses, promotions, and demotions where applicable.
- **Comparison Laboratory** for EDF vs. RMS and MLFQ with vs. without aging.
- **Step-by-step simulation** with queue-state and ready-queue information.
- **Scheduling explanations** that describe why a job was selected and when scheduling events occur.
- **CSV exports** for job tables, event logs, and metrics.

### Interactive controls

- Run a complete simulation.
- Advance one tick at a time.
- Jump to the next scheduling event.
- Play, pause, and adjust simulation speed.
- Start, reset, and load built-in sample workloads.
- Add, edit, and delete tasks or processes, with input validation.

## Getting Started

### Prerequisites

- Python **3.10 or newer**
- pip
- A modern web browser

### 1. Clone the repository

```bash
git clone https://github.com/jaweriawaheed19/rt-mlfq-scheduler-simulator.git
cd rt-mlfq-scheduler-simulator
```

Alternatively, download the repository ZIP from GitHub and extract it.

### 2. Create a virtual environment

**Windows — PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, you can use Command Prompt instead:

```cmd
.venv\Scripts\activate.bat
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Launch the application

```bash
streamlit run app.py
```

Streamlit will provide a local URL, normally:

```text
http://localhost:8501
```

Open that address in your browser to use the simulator.

## Using the Simulator

1. Open the application and choose a scheduling section from the navigation.
2. Select a built-in sample or enter your own workload.
3. Configure the algorithm-specific parameters.
4. Run the simulation or use the step controls to inspect execution.
5. Review the Gantt chart, scheduling events, queue states, and performance metrics.
6. Use the Comparison Lab to compare supported scheduling configurations.
7. Export available simulation results as CSV files when needed.

## Understanding the Algorithms

### Earliest Deadline First (EDF)

EDF is a dynamic-priority scheduling algorithm. At each scheduling decision, the ready job with the earliest absolute deadline is selected.

- Priorities can change as new jobs arrive.
- A newly released job with an earlier deadline can preempt the running job.
- Jobs with equal deadlines follow deterministic tie-breaking rules.

### Rate Monotonic Scheduling (RMS)

RMS is a fixed-priority scheduling algorithm for periodic tasks.

- A shorter task period means a higher scheduling priority.
- Priorities are assigned before simulation.
- The simulator supports periodic releases and preemptive execution.

**Schedulability analysis**

The application calculates processor utilization:

\[
U = \sum_{i=1}^{n}\frac{C_i}{T_i}
\]

It also evaluates the Liu–Layland utilization bound:

\[
U_{\text{bound}} = n(2^{1/n}-1)
\]

The analysis reports whether the task set is guaranteed schedulable under the checked assumptions, inconclusive, overloaded, or not applicable.

### Multilevel Feedback Queue (MLFQ)

MLFQ uses multiple priority queues to schedule processes according to their CPU usage.

- New processes enter the highest-priority queue.
- The CPU selects a process from the highest-priority non-empty queue.
- Processes within a queue are served in FIFO round-robin order.
- A process that consumes its queue's full quantum is demoted when a lower queue exists.
- Processes in the lowest queue rejoin its tail with a fresh quantum.

**Aging**

Aging helps prevent starvation. When a waiting process reaches the configured aging threshold, it can be promoted by a specified number of queue levels. Promotions and demotions are recorded in the simulation events.

## Project Architecture

The project separates scheduling logic, interface components, and application screens.

```text
rt-mlfq-scheduler-simulator/
│
├── app.py
├── requirements.txt
├── .gitignore
│
├── .streamlit/
│   └── config.toml
│
├── scheduler_lab/
│   ├── __init__.py
│   ├── models.py
│   ├── validation.py
│   ├── workloads.py
│   ├── simulator.py
│   ├── runner.py
│   ├── metrics.py
│   ├── schedulability.py
│   ├── comparison.py
│   ├── samples.py
│   ├── export.py
│   │
│   └── policies/
│       ├── __init__.py
│       ├── base.py
│       ├── edf.py
│       ├── rms.py
│       └── mlfq.py
│
├── ui/
│   ├── __init__.py
│   ├── forms.py
│   ├── charts.py
│   ├── components.py
│   ├── state.py
│   └── theme.py
│
├── views/
│   ├── __init__.py
│   ├── home.py
│   ├── realtime.py
│   ├── mlfq.py
│   ├── compare.py
│   ├── details.py
│   └── guide.py
│
└── tests/
    ├── __init__.py
    ├── test_algorithms.py
    ├── test_forms.py
    └── test_support.py
```

| Component | Responsibility |
|---|---|
| `scheduler_lab/` | Core scheduling models, simulation engine, policies, validation, metrics, and analysis. |
| `scheduler_lab/policies/` | Independent implementations of EDF, RMS, and MLFQ scheduling policies. |
| `ui/` | Reusable Streamlit interface components, forms, charts, styling, and session-state helpers. |
| `views/` | Individual application screens. |
| `tests/` | Automated tests for algorithms, validation, metrics, simulation behaviour, and supporting functionality. |
| `app.py` | Application entry point and navigation. |

## Testing

The project uses Python's built-in `unittest` framework.

Run the complete test suite from the project root:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

The tests cover:

- EDF scheduling, preemption, idle time, and deadline misses.
- RMS priority assignment, execution timelines, and deadline behaviour.
- MLFQ queue selection, demotion, round-robin behaviour, and aging.
- Workload validation and input parsing.
- RMS schedulability analysis.
- Scheduling metrics and event ordering.
- Step-by-step simulation consistency.
- Comparison logic and CSV exports.

## Simulation Model and Assumptions

The simulator is educational: it models scheduling behaviour rather than controlling an actual operating system.

- **Single CPU:** All simulations use one simulated processor.
- **Integer time:** Simulation time advances in discrete integer ticks.
- **CPU-bound workloads:** I/O blocking and resource contention are not modelled.
- **Zero context-switch overhead:** Context switches are counted, but their execution cost is assumed to be zero.
- **Preemptive scheduling:** Supported policies can interrupt a running job when their scheduling rules require it.
- **Finite horizon:** Real-time simulation horizons are capped at 5,000 ticks. The application reports when a horizon is capped.
- **RMS analysis assumptions:** The Liu–Layland test checks the assumptions required for its guarantee, including periodic tasks and deadlines equal to periods.

## Limitations

- The simulator does not schedule real operating-system processes.
- Multicore scheduling is not supported.
- I/O blocking, shared-resource contention, and priority inversion are outside the current simulation model.
- Context-switch execution overhead is not included.
- RMS schedulability analysis is a utilization-bound test, not a general proof for every possible task model.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Scheduling engine and application logic |
| Streamlit | Interactive web interface |
| Plotly | Scheduling charts and visualizations |
| pandas | Tabular data handling and CSV-related operations |
| unittest | Automated testing |

---

<div align="center">

**Built as an Operating Systems semester project**

[GitHub Repository](https://github.com/jaweriawaheed19/rt-mlfq-scheduler-simulator)

</div>
