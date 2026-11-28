"""Property-based checks: invariants that must hold for any workload.

Random workloads are generated with a fixed seed, so every run of the suite
checks the same cases. Two results are classical theorems of real-time
scheduling and are checked directly:

* EDF meets every deadline when total utilization is at most 1 (implicit
  deadlines, synchronous release).
* RMS meets every deadline when utilization is within the Liu and Layland bound.

Smaller horizons are used so the whole module runs in well under a second.
"""

import random
import unittest
from fractions import Fraction

from scheduler_lab.comparison import compare_mlfq, compare_realtime
from scheduler_lab.models import MLFQConfig, Process, Task
from scheduler_lab.runner import (
    create_edf_simulator,
    create_mlfq_simulator,
    create_rms_simulator,
    run_edf,
    run_mlfq,
    run_rms,
)
from scheduler_lab.samples import MLFQ_SAMPLES
from scheduler_lab.schedulability import liu_layland_bound
from scheduler_lab.validation import ValidationError


def assert_engine_invariants(test, result):
    """Checks that hold for every simulation, whatever the policy."""
    intervals = result.intervals

    # The timeline covers [0, end_time) exactly once, with no gaps or overlaps.
    cursor = 0
    for iv in intervals:
        test.assertEqual(iv.start, cursor)
        test.assertGreater(iv.end, iv.start)
        cursor = iv.end
    test.assertEqual(cursor, result.end_time)

    # Executed time recorded per job equals the time it occupies on the timeline.
    executed_on_timeline: dict[str, int] = {}
    for iv in intervals:
        if iv.job_id is not None:
            executed_on_timeline[iv.job_id] = executed_on_timeline.get(iv.job_id, 0) + iv.length
    busy = sum(executed_on_timeline.values())
    test.assertEqual(busy, result.metrics.busy_time)

    for summary in result.jobs:
        test.assertEqual(executed_on_timeline.get(summary.job_id, 0), summary.executed)
        test.assertLessEqual(summary.executed, summary.execution)
        test.assertGreaterEqual(summary.waiting, 0)
        if summary.completion is not None:
            test.assertEqual(summary.executed, summary.execution)
            test.assertGreaterEqual(summary.completion, summary.release + summary.execution)
        if summary.start is not None:
            test.assertGreaterEqual(summary.start, summary.release)
            first = next(iv for iv in intervals if iv.job_id == summary.job_id)
            test.assertEqual(first.start, summary.start)
        for iv in intervals:
            if iv.job_id == summary.job_id:
                test.assertGreaterEqual(iv.start, summary.release)

    # A context switch is a change between two different executing jobs.
    busy_sequence = [iv.job_id for iv in intervals if iv.job_id is not None]
    switches = sum(1 for a, b in zip(busy_sequence, busy_sequence[1:]) if a != b)
    test.assertEqual(switches, result.metrics.context_switches)


def random_tasks(rng: random.Random, max_tasks: int = 4, max_period: int = 12):
    tasks = []
    for i in range(rng.randint(1, max_tasks)):
        period = rng.randint(2, max_period)
        execution = rng.randint(1, period)
        tasks.append(Task(f"T{i + 1}", execution=execution, period=period))
    return tasks


def random_processes(rng: random.Random, max_processes: int = 5):
    return [
        Process(f"P{i + 1}", arrival=rng.randint(0, 8), burst=rng.randint(1, 10))
        for i in range(rng.randint(1, max_processes))
    ]


class RandomWorkloadInvariantTests(unittest.TestCase):
    def test_realtime_runs_satisfy_engine_invariants(self):
        rng = random.Random(20260101)
        for _ in range(120):
            tasks = random_tasks(rng)
            for run in (run_edf, run_rms):
                try:
                    result = run(tasks, horizon=60)
                except ValidationError:
                    continue  # RMS rejects sets with aperiodic tasks; none are generated here
                assert_engine_invariants(self, result)

    def test_mlfq_runs_satisfy_engine_invariants(self):
        rng = random.Random(20260102)
        for _ in range(120):
            processes = random_processes(rng)
            quanta = tuple(rng.randint(1, 5) for _ in range(rng.randint(1, 4)))
            threshold = rng.choice([None, rng.randint(1, 8)])
            config = MLFQConfig(quanta=quanta, aging_threshold=threshold, promotion_levels=rng.randint(1, 2))
            result = run_mlfq(processes, config)
            assert_engine_invariants(self, result)
            self.assertTrue(all(j.completion is not None for j in result.jobs))


class SchedulingTheoremTests(unittest.TestCase):
    def test_edf_meets_all_deadlines_when_utilization_at_most_one(self):
        rng = random.Random(11)
        checked = 0
        for _ in range(200):
            tasks = random_tasks(rng)
            utilization = sum(Fraction(t.execution, t.period) for t in tasks)
            if utilization > 1:
                continue
            checked += 1
            result = run_edf(tasks, horizon=60)
            self.assertEqual(result.metrics.deadline_misses, 0, [(t.name, t.execution, t.period) for t in tasks])
        self.assertGreater(checked, 50)  # the generator must produce enough feasible sets

    def test_rms_meets_all_deadlines_when_liu_layland_bound_passes(self):
        rng = random.Random(12)
        checked = 0
        for _ in range(200):
            tasks = random_tasks(rng)
            utilization = sum(t.execution / t.period for t in tasks)
            if utilization >= liu_layland_bound(len(tasks)) - 1e-9:
                continue
            checked += 1
            result = run_rms(tasks, horizon=60)
            self.assertEqual(result.metrics.deadline_misses, 0, [(t.name, t.execution, t.period) for t in tasks])
        self.assertGreater(checked, 40)


class SteppingConsistencyTests(unittest.TestCase):
    def _steps_to_result(self, simulator):
        while not simulator.finished:
            simulator.step()
        return simulator.result()

    def test_stepping_reproduces_full_run_for_every_mlfq_sample(self):
        for sample in MLFQ_SAMPLES:
            full = run_mlfq(list(sample.processes), sample.config, sample.horizon)
            stepped = self._steps_to_result(create_mlfq_simulator(list(sample.processes), sample.config, sample.horizon))
            self.assertEqual(
                [(i.start, i.end, i.job_id) for i in full.intervals],
                [(i.start, i.end, i.job_id) for i in stepped.intervals],
                sample.key,
            )
            self.assertEqual([e.message for e in full.events], [e.message for e in stepped.events], sample.key)

    def test_stepping_reproduces_full_run_for_random_realtime_sets(self):
        rng = random.Random(13)
        for _ in range(30):
            tasks = random_tasks(rng)
            for factory, run in ((create_edf_simulator, run_edf), (create_rms_simulator, run_rms)):
                full = run(tasks, horizon=40)
                stepped = self._steps_to_result(factory(tasks, horizon=40))
                self.assertEqual(
                    [(i.start, i.end, i.job_id) for i in full.intervals],
                    [(i.start, i.end, i.job_id) for i in stepped.intervals],
                )
                self.assertEqual(
                    [j.deadline_status for j in full.jobs],
                    [j.deadline_status for j in stepped.jobs],
                )


class ComparisonConsistencyTests(unittest.TestCase):
    def test_comparison_table_equals_each_underlying_run(self):
        sample = MLFQ_SAMPLES[2]  # starvation and aging
        report = compare_mlfq(list(sample.processes), sample.config.quanta, aging_threshold=3)
        for name, result in report.results.items():
            for key, values in report.metric_values.items():
                self.assertEqual(values[name], getattr(result.metrics, key), (name, key))

    def test_realtime_comparison_reports_rms_as_not_run_for_aperiodic_work(self):
        tasks = [Task("A", execution=1, deadline=5), Task("B", execution=1, period=4)]
        report = compare_realtime(tasks, horizon=8)
        self.assertIn("RMS", report.skipped)
        self.assertNotIn("RMS", report.algorithms)


if __name__ == "__main__":
    unittest.main()
