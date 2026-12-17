# User Manual

## 1. Install (Ubuntu 22.04 or later)

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip make
cd ~
git clone https://github.com/jaweriawaheed19/rt-mlfq-scheduler-simulator.git
cd rt-mlfq-scheduler-simulator
make setup
```

## 2. Start

```bash
make run
```

Open `http://localhost:8501` in a browser. Stop the server with `Ctrl+C`.

## 3. Pages

| Page | Purpose |
|---|---|
| Home | Overview, quick start and a summary of recent runs. |
| Real-Time Scheduling | EDF and RMS on periodic or one-shot tasks, with RMS schedulability analysis. |
| MLFQ Simulator | Multilevel feedback queue with configurable quanta and aging. |
| Comparison Lab | EDF vs RMS, and MLFQ with vs without aging, on the same workload. |
| Simulation Details | Event log, decision explanations, execution intervals, deadline status, CSV downloads. |
| Help and Guide | Algorithm explanations, metric definitions, assumptions and limits. |

## 4. Running a real-time simulation

1. Open **Real-Time Scheduling** and choose EDF or RMS.
2. Load a sample scenario, or add, edit and delete tasks in the task table. Each task has an execution time, and optionally a period, relative deadline and release time. RMS needs every task to have a period.
3. Check the simulation settings (the horizon is chosen automatically when left empty).
4. On the **Full run** tab, press **Run EDF simulation** (or **Run RMS simulation**) to see the Gantt chart, metric cards and job table.
5. For RMS, open **RMS schedulability analysis** to see utilization, the Liu and Layland bound and the verdict.

## 5. Running an MLFQ simulation

1. Open **MLFQ Simulator**.
2. In **Scheduler configuration**, set the queue quanta (top queue first). Enable aging to set the waiting threshold and the number of levels a process is promoted.
3. Load a sample or enter processes with arrival time and burst time.
4. Press **Run MLFQ simulation**. The timeline marks demotions and promotions. The **Queue state explorer** shows which processes sit in each queue at any tick.

## 6. Step-by-step mode

Open the **Step-by-step** tab on either simulator and press **Start / restart**.

| Control | Action |
|---|---|
| Step (1 tick) | Advance one tick. |
| Next event | Advance to the next scheduling decision, release, completion, preemption, demotion or promotion. |
| Play / Pause | Run continuously at the playback speed set by the slider (1 to 10 ticks per second), or stop. |
| Reset | Discard the session; press Start / restart to begin again. |

Editing the inputs does not change a session that is already running; press **Start / restart** to rebuild it.

## 7. Comparing algorithms

Open **Comparison Lab**. It uses the workload last entered on the Real-Time or MLFQ page. Press **Run comparison** for side-by-side metrics, charts and timelines. A metric that does not apply to an algorithm is shown as N/A and is not compared.

## 8. Exporting results

On **Simulation Details**, choose a recorded run and use the download buttons for the job table, event log and metrics as CSV files.

## 9. Command-line helper

```bash
.venv/bin/python scripts/run_workload.py samples/input/rt_edf_wins.json
```

The input format is described in [../samples/README.md](../samples/README.md).

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| `externally-managed-environment` when installing | Use `make setup`, or activate the environment first: `source .venv/bin/activate`. |
| `python3 -m venv` fails | `sudo apt install python3-venv`. |
| Port 8501 already in use | `.venv/bin/python -m streamlit run app.py --server.port 8502`. |
| The browser does not open | Open `http://localhost:8501` manually. |
