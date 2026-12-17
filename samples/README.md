# Samples

Example workloads and the output they produce. They are the same scenarios as the built-in samples in the web interface.

- `input/` holds one JSON workload per scenario.
- `output/` holds the generated CSV files: `<ALGORITHM>_metrics.csv`, `<ALGORITHM>_jobs.csv` and `<ALGORITHM>_events.csv` for each algorithm, inside a folder named after the workload.

Regenerate the output from the project root:

```bash
make samples
```

Run a single workload and print its timeline:

```bash
.venv/bin/python scripts/run_workload.py samples/input/rt_edf_wins.json
```

## Input format

Real-time workload (EDF and RMS):

```json
{
  "name": "Schedulable periodic set",
  "algorithms": ["EDF", "RMS"],
  "horizon": 20,
  "tasks": [
    {"name": "T1", "execution": 1, "period": 4},
    {"name": "T2", "execution": 2, "deadline": 10, "release": 0}
  ]
}
```

- `execution` is required. `period` makes a task periodic; without it the task releases one job at `release`.
- `deadline` (relative) defaults to the period. `release` defaults to 0. `horizon` is optional.
- RMS requires every task to be periodic. A workload that RMS rejects prints `not run` with the reason.

MLFQ workload:

```json
{
  "name": "Mixed processes",
  "algorithms": ["MLFQ"],
  "processes": [{"name": "P1", "arrival": 0, "burst": 8}],
  "mlfq": {"quanta": [2, 4, 8], "aging_threshold": 10, "promotion_levels": 1}
}
```

Omit `aging_threshold` to disable aging.

## Scenarios

| File | Demonstrates |
|---|---|
| `rt_schedulable.json` | Utilization 0.65 is under the RMS bound; EDF and RMS meet every deadline. |
| `rt_edf_wins.json` | Utilization 0.97: EDF meets every deadline, RMS misses one. |
| `rt_overloaded.json` | Utilization 1.35: deadline misses under both algorithms. |
| `rt_aperiodic.json` | EDF preempts for an earlier deadline; RMS rejects aperiodic tasks. |
| `mlfq_mixed.json` | Interactive and CPU-bound processes with demotion. |
| `mlfq_demotion.json` | A CPU-bound process dropping to a lower queue. |
| `mlfq_starvation_no_aging.json` | A long process waits six ticks in a row without aging. |
| `mlfq_starvation_aging.json` | With aging, the same process never waits more than three ticks. |
