"""Tests for the RMS analysis, validation, workloads, metrics, engine stepping,
comparison lab and CSV export."""

import unittest

from scheduler_lab.comparison import compare_mlfq, compare_realtime
from scheduler_lab.export import events_to_csv, jobs_to_csv, metrics_to_csv
from scheduler_lab.models import EventKind, MLFQConfig, Process, Task
from scheduler_lab.runner import create_edf_simulator, create_mlfq_simulator, run_edf, run_mlfq
from scheduler_lab.samples import MLFQ_SAMPLES, REALTIME_SAMPLES, mlfq_sample, realtime_sample
from scheduler_lab.schedulability import (
    VERDICT_GUARANTEED,
    VERDICT_INCONCLUSIVE,
    VERDICT_NOT_APPLICABLE,
    VERDICT_OVERLOADED,
    analyse_rms,
    liu_layland_bound,
)
from scheduler_lab.validation import (
    ValidationError,
    validate_horizon,
    validate_mlfq,
    validate_processes,
    validate_rms_tasks,
    validate_tasks,
)
from scheduler_lab.workloads import build_realtime_jobs, default_realtime_horizon, hyperperiod


class SchedulabilityTests(unittest.TestCase):
    def test_bound_values(self):
        self.assertAlmostEqual(liu_layland_bound(1), 1.0, places=4)
        self.assertAlmostEqual(liu_layland_bound(2), 0.8284, places=4)
        self.assertAlmostEqual(liu_layland_bound(3), 0.7798, places=4)

    def test_guaranteed_when_utilization_below_bound(self):
        # U = 0.25 + 0.2 + 0.2 = 0.65 <= 0.7798
        report = analyse_rms(
            [Task("T1", 1, period=4), Task("T2", 1, period=5), Task("T3", 2, period=10)]
        )
        self.assertAlmostEqual(report.utilization, 0.65, places=4)
        self.assertEqual(report.verdict, VERDICT_GUARANTEED)

    def test_inconclusive_when_bound_exceeded_but_not_overloaded(self):
        # U = 1/3 + 1/4 + 2/5 = 0.9833 > 0.7798, but < 1
        report = analyse_rms(
            [Task("T1", 1, period=3), Task("T2", 1, period=4), Task("T3", 2, period=5)]
        )
        self.assertEqual(report.verdict, VERDICT_INCONCLUSIVE)
        self.assertIn("does not prove", report.explanation)

    def test_overloaded_when_utilization_exceeds_one(self):
        report = analyse_rms([Task("T1", 3, period=4), Task("T2", 3, period=5)])
        self.assertAlmostEqual(report.utilization, 1.35, places=4)
        self.assertEqual(report.verdict, VERDICT_OVERLOADED)

    def test_not_applicable_when_deadline_differs_from_period(self):
        report = analyse_rms([Task("T1", 1, period=10, deadline=5)])
        self.assertEqual(report.verdict, VERDICT_NOT_APPLICABLE)
        failed = [a for a in report.assumptions if "D = T" in a.label]
        self.assertFalse(failed[0].satisfied)

    def test_hyperperiod(self):
        self.assertEqual(hyperperiod([Task("a", 1, period=3), Task("b", 1, period=4)]), 12)
        self.assertIsNone(hyperperiod([Task("a", 1, deadline=3)]))


class ValidationTests(unittest.TestCase):
    def test_empty_task_set(self):
        self.assertTrue(validate_tasks([]))

    def test_duplicate_names_rejected(self):
        errors = validate_tasks([Task("T", 1, period=4), Task("T", 1, period=5)])
        self.assertTrue(any("more than once" in e for e in errors))

    def test_deadline_shorter_than_execution_rejected(self):
        errors = validate_tasks([Task("T", 5, period=10, deadline=3)])
        self.assertTrue(any("can never be met" in e for e in errors))

    def test_aperiodic_without_deadline_rejected(self):
        errors = validate_tasks([Task("A", 2)])
        self.assertTrue(any("explicit relative deadline" in e for e in errors))

    def test_rms_requires_periods(self):
        errors = validate_rms_tasks([Task("A", 1, deadline=3)])
        self.assertTrue(any("RMS requires" in e for e in errors))

    def test_negative_and_zero_values_rejected(self):
        self.assertTrue(validate_tasks([Task("T", 0, period=4)]))
        self.assertTrue(validate_tasks([Task("T", 1, period=4, release=-1)]))
        self.assertTrue(validate_processes([Process("P", -1, 2)]))
        self.assertTrue(validate_processes([Process("P", 0, 0)]))

    def test_mlfq_limits(self):
        self.assertTrue(validate_mlfq(MLFQConfig(quanta=())))
        self.assertTrue(validate_mlfq(MLFQConfig(quanta=(0, 2))))
        self.assertTrue(validate_mlfq(MLFQConfig(quanta=(1,) * 7)))
        self.assertTrue(validate_mlfq(MLFQConfig(quanta=(2, 4), aging_threshold=0)))
        self.assertEqual(validate_mlfq(MLFQConfig(quanta=(2, 4), aging_threshold=3)), [])

    def test_horizon_limits(self):
        self.assertTrue(validate_horizon(0))
        self.assertTrue(validate_horizon(10**6))
        self.assertEqual(validate_horizon(100), [])

    def test_runner_raises_with_messages(self):
        with self.assertRaises(ValidationError) as ctx:
            run_edf([])
        self.assertTrue(ctx.exception.errors)

    def test_all_samples_are_valid(self):
        for sample in REALTIME_SAMPLES:
            self.assertEqual(validate_tasks(list(sample.tasks)), [], sample.key)
        for sample in MLFQ_SAMPLES:
            self.assertEqual(validate_processes(list(sample.processes)), [], sample.key)
            self.assertEqual(validate_mlfq(sample.config), [], sample.key)


class WorkloadTests(unittest.TestCase):
    def test_periodic_releases_and_deadlines(self):
        jobs = build_realtime_jobs([Task("T", 1, period=3)], horizon=10)
        self.assertEqual([j.release for j in jobs], [0, 3, 6, 9])
        self.assertEqual([j.absolute_deadline for j in jobs], [3, 6, 9, 12])
        self.assertEqual([j.job_id for j in jobs], ["T#1", "T#2", "T#3", "T#4"])

    def test_instances_limit(self):
        jobs = build_realtime_jobs([Task("T", 1, period=3, instances=2)], horizon=100)
        self.assertEqual(len(jobs), 2)

    def test_release_offset(self):
        jobs = build_realtime_jobs([Task("T", 1, period=4, release=2)], horizon=10)
        self.assertEqual([j.release for j in jobs], [2, 6])

    def test_default_horizon_is_hyperperiod_plus_offset(self):
        horizon, notes = default_realtime_horizon([Task("a", 1, period=3), Task("b", 1, period=4)])
        self.assertEqual(horizon, 12)
        self.assertEqual(notes, [])

    def test_horizon_cap_produces_note(self):
        tasks = [Task("a", 1, period=997), Task("b", 1, period=991), Task("c", 1, period=983)]
        horizon, notes = default_realtime_horizon(tasks)
        self.assertEqual(horizon, 5000)
        self.assertTrue(notes)


class MetricsTests(unittest.TestCase):
    def test_single_task_metrics_by_hand(self):
        # One job: C=2, released at 0, runs 0-2. Horizon 10, CPU busy 2 of 10 ticks.
        result = run_edf([Task("T", 2, period=10)], horizon=10)
        m = result.metrics
        self.assertEqual(m.completed_jobs, 1)
        self.assertEqual(m.avg_turnaround, 2)
        self.assertEqual(m.avg_waiting, 0)
        self.assertEqual(m.avg_response, 0)
        self.assertEqual(m.cpu_utilization, 20.0)
        self.assertEqual(m.idle_time, 8)

    def test_context_switch_counts_across_idle_gap(self):
        # A runs 0-1, idle 1-3, B runs 3-4. One switch: A's job is followed by B's job.
        result = run_edf(
            [Task("A", 1, deadline=2, release=0), Task("B", 1, deadline=5, release=3)],
            horizon=4,
        )
        self.assertEqual(result.metrics.context_switches, 1)

    def test_mlfq_has_no_deadline_metric(self):
        result = run_mlfq([Process("P", 0, 2)], MLFQConfig(quanta=(2,)), horizon=10)
        self.assertIsNone(result.metrics.deadline_misses)
        self.assertEqual(result.metrics.demotions, 0)

    def test_edf_has_no_queue_transition_metric(self):
        result = run_edf([Task("T", 1, period=4)], horizon=8)
        self.assertIsNone(result.metrics.promotions)
        self.assertIsNone(result.metrics.demotions)

    def test_pending_job_is_not_counted_as_missed(self):
        # T#2 is released at 7 and needs 5 ticks. It is still running at the horizon (10),
        # but its deadline (14) lies after it, so it is pending rather than missed.
        result = run_edf([Task("T", 5, period=7)], horizon=10)
        statuses = {j.job_id: j.deadline_status for j in result.jobs}
        self.assertEqual(statuses["T#1"], "met")
        self.assertEqual(statuses["T#2"], "pending")
        self.assertEqual(result.metrics.deadline_misses, 0)


class EngineTests(unittest.TestCase):
    def test_stepping_matches_full_run(self):
        tasks = [Task("T1", 2, period=5), Task("T2", 4, period=7)]
        full = run_edf(tasks, horizon=20)

        sim = create_edf_simulator(tasks, horizon=20)
        while not sim.finished:
            sim.step_until_event()
        stepped = sim.result()

        self.assertEqual(
            [(iv.start, iv.end, iv.job_id) for iv in full.intervals],
            [(iv.start, iv.end, iv.job_id) for iv in stepped.intervals],
        )
        self.assertEqual(full.metrics, stepped.metrics)

    def test_single_step_advances_one_tick(self):
        sim = create_edf_simulator([Task("T", 2, period=5)], horizon=10)
        sim.step()
        self.assertEqual(sim.time, 1)
        self.assertEqual(sim.running_job.job_id, "T#1")

    def test_partial_result_mid_run(self):
        sim = create_edf_simulator([Task("T", 3, period=10)], horizon=10)
        for _ in range(2):
            sim.step()
        partial = sim.result()
        self.assertEqual(partial.end_time, 2)
        self.assertEqual(partial.metrics.cpu_utilization, 100.0)

    def test_mlfq_run_ends_when_all_processes_finish(self):
        sim = create_mlfq_simulator([Process("P1", 0, 2)], MLFQConfig(quanta=(2,)), horizon=500)
        result = sim.run_to_end()
        self.assertEqual(result.end_time, 2)
        self.assertTrue(sim.finished)

    def test_step_until_event_stops_at_decision(self):
        sim = create_edf_simulator([Task("A", 3, deadline=6, release=0)], horizon=10)
        batch = sim.step_until_event()
        kinds = [e.kind for e in batch]
        self.assertIn(EventKind.RELEASE, kinds)
        self.assertIn(EventKind.DISPATCH, kinds)

    def test_intervals_cover_every_tick(self):
        result = run_edf([Task("T1", 2, period=5), Task("T2", 4, period=7)], horizon=35)
        covered = sum(iv.length for iv in result.intervals)
        self.assertEqual(covered, result.end_time)

    def test_events_are_time_ordered(self):
        result = run_edf([Task("T1", 2, period=5), Task("T2", 4, period=7)], horizon=35)
        times = [e.time for e in result.events]
        self.assertEqual(times, sorted(times))


class ComparisonTests(unittest.TestCase):
    def test_rms_skipped_for_aperiodic_workload(self):
        report = compare_realtime([Task("A", 2, deadline=5)], horizon=10)
        self.assertIn("RMS", report.skipped)
        self.assertEqual(report.algorithms, ["EDF"])

    def test_edf_meets_deadlines_that_rms_misses(self):
        tasks = [Task("T1", 2, period=5), Task("T2", 4, period=7)]
        report = compare_realtime(tasks, horizon=35)
        misses = report.metric_values["deadline_misses"]
        self.assertEqual(misses["EDF"], 0)
        self.assertGreaterEqual(misses["RMS"], 1)
        self.assertTrue(any("missed fewer deadlines" in f for f in report.findings))

    def test_metric_not_applicable_is_absent_from_table(self):
        report = compare_realtime([Task("T", 1, period=4)], horizon=8)
        self.assertNotIn("promotions", report.metric_values)
        self.assertIn("deadline_misses", report.metric_values)

    def test_aging_comparison_reports_longest_wait(self):
        processes = list(mlfq_sample("mlfq_starvation").processes)
        report = compare_mlfq(processes, quanta=(1, 4), aging_threshold=3)
        longest = report.metric_values["longest_wait"]
        self.assertEqual(longest["MLFQ (no aging)"], 6)
        self.assertEqual(longest["MLFQ + aging"], 3)
        self.assertTrue(any("longest uninterrupted wait" in f for f in report.findings))

    def test_aging_disabled_is_explained(self):
        report = compare_mlfq([Process("P", 0, 2)], quanta=(2,), aging_threshold=None)
        self.assertIn("MLFQ + aging", report.skipped)


class ExportTests(unittest.TestCase):
    def test_csv_headers_and_row_counts(self):
        result = run_edf([Task("T", 1, period=4)], horizon=8)
        jobs_csv = jobs_to_csv(result).splitlines()
        self.assertTrue(jobs_csv[0].startswith("job,task,release"))
        self.assertEqual(len(jobs_csv), 1 + len(result.jobs))
        self.assertIn("metric,value", metrics_to_csv(result.metrics))
        self.assertTrue(events_to_csv(result).startswith("time,event,job,message"))

    def test_realtime_sample_lookup(self):
        self.assertEqual(realtime_sample("rt_schedulable").key, "rt_schedulable")
        with self.assertRaises(KeyError):
            realtime_sample("missing")


if __name__ == "__main__":
    unittest.main()
