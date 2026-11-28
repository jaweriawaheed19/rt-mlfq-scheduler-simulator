# OS Scheduler Lab

An interactive simulator for **Earliest Deadline First (EDF)**, **Rate Monotonic Scheduling (RMS)** with
its schedulability test, and a **Multilevel Feedback Queue (MLFQ)** with **aging**. Built for the
Operating Systems semester project, *Project Idea #14: Real-time and MLFQ scheduler simulator*.

Python 3.10+ · Streamlit (GUI) · Plotly (charts) · pandas (tables) · standard library for the engine.

---

## 1. Quick start

```bash
# from the project folder, in a terminal inside VS Code
python -m venv .venv
# Windows:    .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501.

To run the tests:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
# or, with pytest installed:  pytest -q
```

### Using VS Code
Open the folder (`File > Open Folder`), select the interpreter from `.venv` (`Ctrl+Shift+P`, then
*Python: Select Interpreter*), and run `streamlit run app.py` in the integrated terminal.

---

## 2. What the simulator does

| Area | Features |
|---|---|
| **EDF** | Dynamic priority by absolute deadline; preemption on an earlier deadline; deterministic tie-breaking; deadline-miss detection. |
| **RMS** | Fixed priority by period (shorter period, higher priority); periodic releases; preemptive execution. |
| **RMS schedulability** | Utilization U = Σ C/T; Liu–Layland bound n(2^(1/n) − 1); verdicts *guaranteed*, *inconclusive*, *overloaded* or *not applicable*; explicit assumption checks. |
| **MLFQ** | Configurable queues and quanta; placement in the top queue; FIFO round robin per queue; allotment accounting; demotion after a full quantum; bottom queue round robin. |
| **Aging** | Wait-threshold promotion by a configurable number of levels; promotion events logged and charted. |
| **Timeline** | Gantt chart with idle intervals, release markers and deadline markers. |
| **Metrics** | Waiting, turnaround, response, longest uninterrupted wait, CPU utilization, context switches, completed jobs, deadline misses, promotions and demotions. |
| **Controls** | Full run; step (one tick); next event; play, pause and speed; start and reset. |
| **Editors** | Create, edit and delete tasks or processes; reset; load sample scenarios; full validation with clear messages. |
| **Extra 1** | Comparison Laboratory: EDF vs RMS, and MLFQ with vs without aging, with N/A-aware tables and charts. |
| **Extra 2** | Step-by-step interactive simulation with queue state and ready-queue view. |
| **Extra 3** | Scheduling decision explanations for every dispatch, preemption, demotion and promotion. |
| **Own feature** | CSV export of job tables, event logs and metrics. *Replace or extend this with your group's own feature.* |

---

## 3. Project structure

```
os_scheduler_lab/
├── app.py                      Streamlit entry point and navigation
├── requirements.txt            Runtime dependencies
├── requirements-dev.txt        Adds pytest for testing
├── .streamlit/config.toml      Theme settings
├── scheduler_lab/              Core engine (no Streamlit imports)
│   ├── models.py               Data types: Task, Process, Job, Interval, Event, Metrics, results
│   ├── validation.py           Input rules and error messages
│   ├── workloads.py            Expands tasks into periodic jobs; default horizons; RMS priorities
│   ├── simulator.py            Tick-based engine: clock, admission, dispatch, preemption, events
│   ├── policies/
│   │   ├── base.py             Abstract Policy interface
│   │   ├── edf.py              Earliest Deadline First
│   │   ├── rms.py              Rate Monotonic priorities
│   │   └── mlfq.py             Multilevel feedback queue with aging
│   ├── metrics.py              Metric definitions and calculations
│   ├── schedulability.py       RMS utilization test and assumption checks
│   ├── runner.py               Public API: create and run simulations
│   ├── comparison.py           Comparison Laboratory logic
│   ├── samples.py              Built-in sample scenarios
│   └── export.py               CSV export
├── ui/                         Streamlit building blocks
│   ├── forms.py                Editor table to workload conversion (pure Python)
│   ├── charts.py               Plotly Gantt and comparison figures
│   ├── components.py           Metric cards, tables, schedulability panel, step-by-step controls
│   ├── state.py                Session-state keys and helpers
│   └── theme.py                Palette, CSS and status labels
├── views/                      One module per screen
│   ├── home.py                 Dashboard
│   ├── realtime.py             Real-Time Scheduling (EDF and RMS)
│   ├── mlfq.py                 MLFQ Simulator
│   ├── compare.py              Comparison Laboratory
│   ├── details.py              Simulation Details and exports
│   └── guide.py                Help and Algorithm Guide
├── tests/                      Unit, scenario and regression tests
└── docs/
    ├── VIVA_NOTES.md           Explanations for the demonstration and viva
    └── TEST_RESULTS.txt        Captured output of the test suite
```

The layering is deliberate. `scheduler_lab/` contains all scheduling logic and has no dependency on
Streamlit, so every algorithm can be tested directly. The `ui/` and `views/` packages only display
what the engine returns.

---

## 4. Simulation model and assumptions

- **One simulated CPU.** Time advances in integer *ticks*. A job that finishes its last tick during
  tick *t* completes at *t + 1*.
- **CPU-bound jobs.** No I/O blocking.
- **Free preemption.** Context-switch overhead is zero.
- **Deterministic ties.** Earlier deadline first, then earlier release, then earlier admission. EDF
  and RMS never preempt on an equal deadline or priority.
- **Horizon.** Real-time runs cover the whole horizon (default: one hyperperiod plus the latest
  release, capped at 5000 ticks). MLFQ runs stop when the last process finishes.
- **RMS analysis** assumes periodic tasks, deadline equal to period, independent tasks, fixed
  priorities and free preemption. When an assumption fails, the bound is reported as *not applicable*.

Full metric definitions are in the in-app **Help and Guide** screen and in `scheduler_lab/metrics.py`.

---

## 5. Worked examples

Every sample in the app is designed to show one idea. The table gives the result you should see.

| Sample | What it shows | Expected result |
|---|---|---|
| Schedulable periodic set | U = 0.65 is below the RMS bound (0.7798) | RMS and EDF both meet every deadline; verdict *guaranteed* |
| Deadline pressure | U = 0.97 is above the bound | EDF meets all deadlines; RMS misses one (T2#1 finishes at t=8, deadline t=7) |
| Overloaded set | U = 1.35 | Misses under both algorithms; verdict *overloaded* |
| Aperiodic jobs | Earlier-deadline preemption | EDF preempts A at t=1; RMS is not applicable |
| MLFQ queue demotion | Full quantum used at the top queue | P1 is demoted; P2 runs first in queue 0 |
| MLFQ starvation | Steady short arrivals | Without aging, L waits 6 ticks uninterrupted; with aging (threshold 3), at most 3 |

A hand-worked version of the EDF/RMS and MLFQ timelines is in `tests/test_algorithms.py`.

---

## 6. Testing

- `tests/test_algorithms.py`: EDF, RMS and MLFQ timelines checked against hand calculations.
- `tests/test_support.py`: schedulability bounds and verdicts, validation rules, workload expansion,
  metrics by hand, step-by-step equivalence, comparison logic and CSV export.
- `tests/test_forms.py`: editor parsing, including the float values Streamlit returns.

The latest captured output is in `docs/TEST_RESULTS.txt`.

---

## 7. Limitations

- Single CPU only. No multicore, no kernel integration, no real processes.
- No resource sharing or I/O, so priority inversion is not modelled.
- Context-switch cost is zero, which flatters algorithms with many switches.
- The horizon is capped at 5000 ticks. Long hyperperiods are truncated and the app says so.

---

## 8. Team and attribution

Replace the placeholders below before submission.

- Group members: `_____________________`
- Own feature (course requirement): `_____________________`
- Instructor: `_____________________`
