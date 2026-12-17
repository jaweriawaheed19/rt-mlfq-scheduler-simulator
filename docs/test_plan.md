# Test Plan

## Strategy

The scheduling engine is tested directly, without the web interface. Tests fall into four groups:

1. **Hand-verified timelines.** Small workloads whose correct schedule was worked out by hand and is asserted tick by tick.
2. **Unit tests.** Validation, workload generation, metrics, schedulability analysis, comparison and CSV export.
3. **Property and theorem tests.** Invariants on seeded random workloads (for example, the timeline covers the run exactly once and executed time matches busy time) and classical results (EDF meets every deadline when utilization is at most 1; RMS meets every deadline when utilization is under the Liu and Layland bound).
4. **Sample-workload tests.** Every file in `samples/input/` is run and compared with the stored output in `tests/expected/`, and facts stated in each scenario description are checked independently.

## Running

```bash
make test
```

All 116 tests run in well under a second. A passing run ends with `OK`.

## Test cases by area

| Area | Test class (file) | Tests | What is checked |
|---|---|---|---|
| EDF | `EDFTests` (test_algorithms) | 5 | Earliest-deadline selection, preemption by an earlier deadline, idle time, deadline misses. |
| RMS | `RMSTests` (test_algorithms) | 4 | Shorter period gets higher priority, timelines, deadline behaviour. |
| MLFQ | `MLFQTests` (test_algorithms) | 8 | Queue selection, demotion, round robin in a queue, aging promotion, lowest-queue rejoin. |
| Simultaneous releases | `SimultaneousReleaseTests` (test_algorithms) | 3 | Fixed admission order for jobs released at the same tick. |
| Input parsing | `TaskParsingTests`, `ProcessParsingTests`, `QuantaParsingTests` (test_forms) | 14 | Accepting valid input and rejecting malformed task, process and quanta entries. |
| Validation | `ValidationTests`, `ValidationBranchTests` (test_support) | 21 | Bad names, durations, periods, deadlines, quanta, aging settings and horizons. |
| Workloads | `WorkloadTests`, `DefaultHorizonTests` (test_support) | 9 | Periodic releases, offsets, instance limits, default and capped horizons. |
| Metrics | `MetricsTests` (test_support) | 5 | Waiting, turnaround, response time, utilization, N/A handling. |
| Schedulability | `SchedulabilityTests` (test_support) | 6 | Utilization, Liu and Layland bound, guaranteed, inconclusive, overloaded and not-applicable verdicts. |
| Engine | `EngineTests`, `EngineAccessorTests`, `EdgeCaseTests` (test_support) | 16 | Stepping, next-event stepping, context switches, finishing, edge cases. |
| Comparison | `ComparisonTests`, `ComparisonFindingTests` (test_support) | 6 | Side-by-side reports and generated findings. |
| Export | `ExportTests` (test_support) | 2 | CSV content for jobs, events and metrics. |
| Random workloads | `RandomWorkloadInvariantTests` (test_properties) | 2 | Timeline has no gaps or overlaps, executed time matches busy time, context switches match the timeline. |
| Theorems | `SchedulingTheoremTests` (test_properties) | 2 | EDF optimality at U <= 1; RMS guarantee under the utilization bound. |
| Stepping | `SteppingConsistencyTests` (test_properties) | 2 | Step-by-step results equal full-run results. |
| Comparison consistency | `ComparisonConsistencyTests` (test_properties) | 2 | Comparison results equal the individual runs; RMS is reported as not run for aperiodic work. |
| Sample workloads | `GoldenOutputTests`, `DocumentedExpectationTests`, `CommandLineTests` (test_samples) | 9 | Output matches `tests/expected/`; scenario facts hold; the command-line helper works. |
| **Total** | | **116** | |

## Sample scenarios and their expected results

| Scenario | Algorithm | Expected result | Checked by |
|---|---|---|---|
| `rt_schedulable` | EDF, RMS | 0 deadline misses (U = 0.65, under the RMS bound 0.7798). | `DocumentedExpectationTests` |
| `rt_edf_wins` | EDF | 0 deadline misses (U = 0.97). | `DocumentedExpectationTests` |
| `rt_edf_wins` | RMS | At least 1 miss; job T2#1 completes at t = 8, after its deadline t = 7. | `DocumentedExpectationTests` |
| `rt_overloaded` | EDF, RMS | Deadline misses under both (U = 1.35). | `DocumentedExpectationTests` |
| `rt_aperiodic` | EDF | Timeline A (0-1), B (1-3), A (3-6): B preempts A for its earlier deadline. | `DocumentedExpectationTests` |
| `rt_aperiodic` | RMS | Rejected: aperiodic tasks have no period. | `DocumentedExpectationTests` |
| `mlfq_demotion` | MLFQ | 0 promotions, at least 1 demotion; P1 runs 0-2, then P2 runs 2-4. | `DocumentedExpectationTests` |
| `mlfq_starvation_no_aging` | MLFQ | Longest uninterrupted wait of 6 ticks. | `DocumentedExpectationTests` |
| `mlfq_starvation_aging` | MLFQ | Longest wait of at most 3 ticks, at least 1 promotion. | `DocumentedExpectationTests` |
| All scenarios | All | CSV output identical to `tests/expected/`. | `GoldenOutputTests` |

## Maintaining expected output

If an intentional engine change alters the output, review the differences first. Then run `make samples` and copy `samples/output/` over `tests/expected/`.
