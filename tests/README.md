# Tests

All tests use Python's `unittest`. Run them from the project root:

```bash
make test
```

| File | Covers |
|---|---|
| `test_algorithms.py` | Hand-verified EDF, RMS and MLFQ timelines, preemption, demotion, aging, simultaneous releases. |
| `test_support.py` | Validation, workload generation, metrics, schedulability analysis, engine behaviour, comparison, CSV export, edge cases. |
| `test_forms.py` | Parsing and validation of task, process and quanta input. |
| `test_properties.py` | Invariants on random workloads, scheduling theorems, stepping consistency. |
| `test_samples.py` | Runs every file in `samples/input/` and compares the result with `expected/`; checks facts stated in each scenario description. |

`expected/` holds the expected CSV output for each sample workload, one folder per scenario. If an intentional change to the engine alters the output, review the difference, then regenerate with `make samples` and copy `samples/output/` into `tests/expected/`.
