<div align="center">

# RT-MLFQ Scheduler Lab

### An Interactive Real-Time and Multilevel Feedback Queue Scheduling Simulator

[![Ubuntu](https://img.shields.io/badge/Ubuntu-22.04%2B-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)](https://ubuntu.com/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Interactive%20UI-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Plotly](https://img.shields.io/badge/Plotly-Visualizations-3F4F75?style=for-the-badge&logo=plotly&logoColor=white)](https://plotly.com/python/)

**Explore CPU scheduling, visualize execution timelines, compare algorithms, and understand scheduling decisions — one simulation at a time.**

</div>

## Overview

**RT-MLFQ Scheduler Lab** is an interactive CPU scheduling simulator developed as an Operating Systems semester project. It brings together two areas of CPU scheduling in one application:

- **Real-time scheduling:** Earliest Deadline First (EDF) and Rate Monotonic Scheduling (RMS), including RMS schedulability analysis.
- **Multilevel Feedback Queue scheduling:** Configurable MLFQ queues, time quanta, process demotion, and aging-based promotion.

The application lets users define workloads, run or step through simulations, inspect scheduling decisions, visualize CPU activity, and compare algorithm behaviour through metrics and charts.

The scheduling engine is separated from the Streamlit interface, making the core simulation logic independently testable.

## Project Information

| | |
|---|---|
| **Course** | Operating Systems |
| **Group members** | Amna Aamir (022), Jaweria Waheed (054) |
| **Environment** | Ubuntu 22.04 or later, Python 3.10 or later |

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

The simulator runs on **Ubuntu 22.04 or later** (native install, virtual machine, or WSL2).

### Prerequisites

Install Git, Python 3 with `venv` support, pip and GNU Make:

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip make
python3 --version   # must be 3.10 or newer
```

### 1. Clone the repository

```bash
cd ~
git clone https://github.com/jaweriawaheed19/rt-mlfq-scheduler-simulator.git
cd rt-mlfq-scheduler-simulator
```

### 2. Build (create the environment and install dependencies)

```bash
make setup
```

This creates a `.venv/` virtual environment and installs the packages listed in `requirements.txt`.

### 3. Run the application

```bash
make run
```

Streamlit prints a local URL, normally:

```text
http://localhost:8501
```

Open it in Firefox or any other browser. Press `Ctrl+C` in the terminal to stop the server.

### 4. Run the tests

```bash
make test
```

### Make targets

| Command | Description |
|---|---|
| `make setup` | Create `.venv` and install dependencies. |
| `make run` | Start the web application. |
| `make test` | Run the full automated test suite. |
| `make samples` | Regenerate the CSV results in `samples/output/` from `samples/input/`. |
| `make clean` | Remove `.venv` and cache files. |

### Manual setup (without Make)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

On later sessions, only the last two lines of the manual route are needed (`source .venv/bin/activate`, then `streamlit run app.py`).

### Running a workload without the web interface

The helper script `scripts/run_workload.py` runs a JSON workload through the same engine and prints a summary:

```bash
.venv/bin/python scripts/run_workload.py samples/input/rt_edf_wins.json
.venv/bin/python scripts/run_workload.py samples/input/mlfq_mixed.json --out /tmp/results
```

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

$$
U = \sum_{i=1}^{n}\frac{C_i}{T_i}
$$

It also evaluates the Liu–Layland utilization bound:

$$
U_{\text{bound}} = n(2^{1/n}-1)
$$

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

## Repository Structure

```text
rt-mlfq-scheduler-simulator/
├── README.md
├── Makefile                 # setup, run, test, samples, clean
├── requirements.txt
├── app.py                   # application entry point and navigation
│
├── scheduler_lab/           # scheduling engine (no UI code)
│   ├── models.py            # Task, Process, Job, Metrics, SimulationResult
│   ├── validation.py        # input validation
│   ├── workloads.py         # job generation and horizons
│   ├── simulator.py         # tick-based simulation engine
│   ├── runner.py            # public run/create functions
│   ├── metrics.py           # performance metrics
│   ├── schedulability.py    # RMS utilization analysis
│   ├── comparison.py        # algorithm comparison
│   ├── samples.py           # built-in scenarios
│   ├── export.py            # CSV export
│   └── policies/            # edf.py, rms.py, mlfq.py, base.py
│
├── ui/                      # Streamlit components, forms, charts, theme
├── views/                   # application screens (home, realtime, mlfq, ...)
├── scripts/                 # run_workload.py: command-line helper
│
├── tests/                   # automated tests (116)
│   ├── test_*.py            # unittest test modules
│   └── expected/            # expected CSV output for the sample workloads
│
├── samples/
│   ├── input/               # example workloads (JSON)
│   └── output/              # results generated from the inputs (CSV)
│
└── docs/                    # architecture, user manual and test documentation
```

| Component | Responsibility |
|---|---|
| `scheduler_lab/` | Core scheduling models, simulation engine, policies, validation, metrics, and analysis. |
| `scheduler_lab/policies/` | Independent implementations of EDF, RMS, and MLFQ scheduling policies. |
| `ui/` | Reusable Streamlit interface components, forms, charts, styling, and session-state helpers. |
| `views/` | Individual application screens. |
| `scripts/` | Command-line helper that runs JSON workloads without the interface. |
| `tests/` | Automated tests for algorithms, validation, metrics, simulation behaviour, sample workloads and supporting functionality. |
| `samples/` | Example input workloads and the output they produce. |
| `docs/` | Architecture notes, user manual and test plan. |
| `app.py` | Application entry point and navigation. |

## Testing

The project uses Python's built-in `unittest` framework. From the project root:

```bash
make test
```

or, with the virtual environment active:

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
- Sample workloads, compared against the expected output stored in `tests/expected/`.

See [docs/test_plan.md](docs/test_plan.md) for the full test-case table.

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
| GNU Make | Setup, run and test shortcuts |

<div align="center">

**Built as an Operating Systems semester project**

[GitHub Repository](https://github.com/jaweriawaheed19/rt-mlfq-scheduler-simulator)

</div>
