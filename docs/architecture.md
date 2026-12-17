# Architecture

## Layers

The scheduling engine does not import any interface code. The Streamlit interface calls the engine through one small module, `scheduler_lab/runner.py`. The same entry points are used by the tests and by `scripts/run_workload.py`.

```mermaid
flowchart TD
    A[app.py: navigation] --> V[views/: home, realtime, mlfq, compare, details, guide]
    V --> U[ui/: forms, charts, components, state, theme]
    V --> R[scheduler_lab/runner.py]
    U --> R
    S[scripts/run_workload.py] --> R
    T[tests/] --> R
    R --> VAL[validation.py]
    R --> W[workloads.py: job generation]
    R --> SIM[simulator.py: tick engine]
    SIM --> P[policies/: EDF, RMS, MLFQ]
    SIM --> M[metrics.py]
    R --> SCH[schedulability.py]
    R --> C[comparison.py]
    SIM --> X[export.py: CSV]
```

## Modules

| Module | Responsibility |
|---|---|
| `models.py` | Data classes: `Task`, `Process`, `MLFQConfig`, `Job`, `Interval`, `Event`, `Metrics`, `SimulationResult`. |
| `validation.py` | Checks tasks, processes, MLFQ settings and horizon; raises `ValidationError` with readable messages. |
| `workloads.py` | Builds the list of jobs for a horizon (periodic releases, offsets, deadlines) and chooses default horizons. |
| `simulator.py` | Owns the clock, job admission, dispatch, preemption, context-switch counting, deadline-miss detection, timeline and event log. |
| `policies/` | One class per algorithm. A policy answers one question: which ready job runs now, and why. |
| `metrics.py` | Waiting, turnaround and response time, longest uninterrupted wait, CPU utilization, switches, misses. |
| `schedulability.py` | RMS utilization `U = sum(C/T)` against the Liu and Layland bound `n(2^(1/n) - 1)`. |
| `comparison.py` | Runs compatible algorithms on one workload and builds a side-by-side report. |
| `export.py` | CSV text for jobs, events and metrics. |
| `runner.py` | Public `create_*_simulator` and `run_*` functions. Validate first, then build and run. |

## Simulation loop

The engine advances one tick per `step()` call. During tick `t` the CPU runs one job for the interval `[t, t+1)`. A job that finishes its last unit in tick `t` has completion time `t + 1`.

```mermaid
flowchart TD
    A[Start tick t] --> B[1. Release jobs whose release time has arrived]
    B --> C[2. Ask the policy which ready job runs, and why]
    C --> D{Different from the previous job?}
    D -- yes --> E[3. Record preemption and dispatch, count context switch]
    D -- no --> F[Keep running]
    E --> G[4. Run the chosen job for one tick, or idle]
    F --> G
    G --> H{5. Job finished?}
    H -- yes --> I[Record completion, report a late finish as a deadline miss]
    H -- no --> J[6. Policy hook: quantum accounting, demotion and aging for MLFQ]
    I --> J
    J --> K[7. Report unfinished jobs that are past their deadline]
    K --> L[Next tick]
```

Because the engine knows nothing about specific algorithms, one loop serves EDF, RMS and MLFQ. Full runs (`run_to_end`), the step-by-step view (`step`) and the "next event" control (`step_until_event`) all use it.

## Policies

| Policy | Selection rule |
|---|---|
| EDF | Earliest absolute deadline. A newly released job with an earlier deadline preempts the running job. Ties keep the running job. |
| RMS | Shortest period has the highest fixed priority. Same-priority jobs run in release order. |
| MLFQ | Highest-priority non-empty queue, FIFO round robin inside a queue. A job that uses its full quantum moves down one queue. With aging, a job that waits for the threshold moves up by the configured number of levels. |

Ties are broken deterministically: earlier deadline, then earlier release, then earlier admission order.

## Key design decisions

- **Engine independent of the interface.** The engine can be tested without Streamlit, which is how all 116 tests run.
- **Integer ticks.** Time is discrete, so timelines are exact and can be checked by hand.
- **Validation at the boundary.** Every public run function validates its input first.
- **Explained decisions.** Each policy returns a reason string with its choice, shown in the Simulation Details page.
