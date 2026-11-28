"""Hand-verified timelines for EDF, RMS and MLFQ.

Each expected timeline below was worked out on paper before the test was
written, using the rules in the Help page. Tests therefore check the simulator
against independent reasoning, not against its own previous output.
"""

import unittest

from scheduler_lab.models import EventKind, MLFQConfig, Process, Task
from scheduler_lab.runner import run_edf, run_mlfq, run_rms
from scheduler_lab.workloads import rms_priority_ranks


def spans(result):
    """Return the timeline as (start, end, job_id) tuples, idle as None."""
    return [(iv.start, iv.end, iv.job_id) for iv in result.intervals]


def job(result, job_id):
    return next(j for j in result.jobs if j.job_id == job_id)


class EDFTests(unittest.TestCase):
    def test_earliest_deadline_runs_first_and_preempts(self):
        # T1 (C=2, T=5) and T2 (C=4, T=7): deadlines 5 and 7 at t=0.
        # T1#1 runs first. T2#1 then runs; T1#2 (deadline 10) does not
        # preempt T2#1 (deadline 7), so T2#1 finishes at t=6.
        result = run_edf([Task("T1", 2, period=5), Task("T2", 4, period=7)], horizon=10)
        self.assertEqual(
            spans(result),
            [(0, 2, "T1#1"), (2, 6, "T2#1"), (6, 8, "T1#2"), (8, 10, "T2#2")],
        )

    def test_no_preemption_on_equal_deadline(self):
        # A: C=3, released 0, deadline 6. B: C=1, released 2, deadline 6 (tie).
        # A keeps the CPU on the tie.
        result = run_edf(
            [Task("A", 3, deadline=6, release=0), Task("B", 1, deadline=4, release=2)],
            horizon=10,
        )
        self.assertEqual(spans(result), [(0, 3, "A#1"), (3, 4, "B#1"), (4, 10, None)])
        self.assertFalse(any(e.kind == EventKind.PREEMPT for e in result.events))

    def test_late_completion_is_a_deadline_miss(self):
        # Two jobs released at 0 with deadline 3 and C=2 each. The second runs 2-4
        # and misses its deadline by one tick.
        result = run_edf(
            [Task("A", 2, deadline=3, release=0), Task("B", 2, deadline=3, release=0)],
            horizon=10,
        )
        self.assertEqual(job(result, "A#1").deadline_status, "met")
        self.assertEqual(job(result, "B#1").deadline_status, "missed")
        self.assertEqual(result.metrics.deadline_misses, 1)
        misses = [e for e in result.events if e.kind == EventKind.DEADLINE_MISS]
        self.assertEqual(len(misses), 1)
        self.assertEqual(misses[0].time, 4)

    def test_idle_time_is_recorded(self):
        # A is released at 0 with deadline 2; B is released at 3. The CPU is idle at t=1 and t=2.
        result = run_edf(
            [Task("A", 1, deadline=2, release=0), Task("B", 1, deadline=5, release=3)],
            horizon=4,
        )
        self.assertEqual(spans(result), [(0, 1, "A#1"), (1, 3, None), (3, 4, "B#1")])
        self.assertEqual(result.metrics.idle_time, 2)

    def test_aperiodic_preemption(self):
        # A: C=4, released 0, deadline 10. B: C=2, released 1, deadline 4 (abs 5).
        # B has the earlier deadline, so it preempts A at t=1.
        result = run_edf(
            [Task("A", 4, deadline=10, release=0), Task("B", 2, deadline=4, release=1)],
            horizon=20,
        )
        self.assertEqual(spans(result), [(0, 1, "A#1"), (1, 3, "B#1"), (3, 6, "A#1"), (6, 20, None)])
        self.assertEqual(result.metrics.context_switches, 2)
        self.assertEqual(result.metrics.deadline_misses, 0)


class RMSTests(unittest.TestCase):
    def test_shorter_period_gets_higher_priority(self):
        tasks = [Task("Slow", 1, period=10), Task("Fast", 1, period=4)]
        ranks = rms_priority_ranks(tasks)
        self.assertEqual(ranks["Fast"], 0)
        self.assertEqual(ranks["Slow"], 1)

    def test_fixed_priority_timeline(self):
        # T1 (C=2, T=5) has higher priority than T2 (C=4, T=7). At t=5 T1#2 preempts T2#1.
        result = run_rms([Task("T1", 2, period=5), Task("T2", 4, period=7)], horizon=10)
        self.assertEqual(
            spans(result),
            [(0, 2, "T1#1"), (2, 5, "T2#1"), (5, 7, "T1#2"), (7, 8, "T2#1"), (8, 10, "T2#2")],
        )

    def test_rms_misses_where_edf_meets(self):
        # Same task set: T2#1 finishes at t=8, one tick after its deadline t=7.
        tasks = [Task("T1", 2, period=5), Task("T2", 4, period=7)]
        rms = run_rms(tasks, horizon=10)
        edf = run_edf(tasks, horizon=10)
        self.assertEqual(job(rms, "T2#1").deadline_status, "missed")
        self.assertEqual(rms.metrics.deadline_misses, 1)
        self.assertEqual(edf.metrics.deadline_misses, 0)

    def test_rms_rejects_aperiodic_tasks(self):
        from scheduler_lab.validation import ValidationError

        with self.assertRaises(ValidationError):
            run_rms([Task("A", 2, deadline=5)], horizon=10)


class MLFQTests(unittest.TestCase):
    def test_demotion_after_full_quantum(self):
        # Quanta (2, 4). P1 (burst 5, arrival 0) uses its 2-tick quantum and drops
        # to queue 1. P2 (burst 2, arrival 1) is in queue 0 and runs at t=2.
        result = run_mlfq(
            [Process("P1", 0, 5), Process("P2", 1, 2)],
            MLFQConfig(quanta=(2, 4), aging_threshold=None),
            horizon=50,
        )
        self.assertEqual(spans(result), [(0, 2, "P1"), (2, 4, "P2"), (4, 7, "P1")])
        self.assertEqual(result.metrics.demotions, 1)
        self.assertEqual(result.metrics.promotions, 0)
        self.assertEqual(result.metrics.context_switches, 2)
        self.assertEqual(job(result, "P1").waiting, 2)
        self.assertEqual(job(result, "P2").waiting, 1)
        self.assertEqual(job(result, "P2").response_time, 1)

    def test_same_queue_process_does_not_preempt(self):
        # Quanta (3, 3). P1 is running in queue 0 with quantum left when P2 arrives
        # in queue 0. P1 keeps the CPU until its quantum ends at t=3.
        result = run_mlfq(
            [Process("P1", 0, 5), Process("P2", 1, 1)],
            MLFQConfig(quanta=(3, 3), aging_threshold=None),
            horizon=50,
        )
        self.assertEqual(spans(result), [(0, 3, "P1"), (3, 4, "P2"), (4, 6, "P1")])
        self.assertFalse(any(e.kind == EventKind.PREEMPT for e in result.events))

    def test_higher_queue_arrival_preempts_lower_queue(self):
        # Quanta (2, 4). P1 is demoted to queue 1 at t=2 and keeps running there
        # while queue 0 is empty, so 0-3 is one continuous P1 interval. P2 arrives
        # at t=3 in queue 0 and preempts P1. P1 keeps its queue-1 level and resumes at t=5.
        result = run_mlfq(
            [Process("P1", 0, 10), Process("P2", 3, 2)],
            MLFQConfig(quanta=(2, 4), aging_threshold=None),
            horizon=50,
        )
        self.assertEqual(spans(result)[:2], [(0, 3, "P1"), (3, 5, "P2")])
        preempts = [e for e in result.events if e.kind == EventKind.PREEMPT]
        self.assertEqual(len(preempts), 1)
        self.assertEqual(preempts[0].job_id, "P1")
        resume = [e for e in result.events if e.kind == EventKind.DISPATCH and e.job_id == "P1" and e.time == 5]
        self.assertTrue(resume and "queue 1" in resume[0].message)

    def test_completion_within_quantum_is_not_demoted(self):
        result = run_mlfq(
            [Process("P1", 0, 2)], MLFQConfig(quanta=(2, 4), aging_threshold=None), horizon=20
        )
        self.assertEqual(spans(result), [(0, 2, "P1")])
        self.assertEqual(result.metrics.demotions, 0)
        self.assertEqual(job(result, "P1").completion, 2)

    def test_bottom_queue_is_round_robin(self):
        # One queue with quantum 2. P1 and P2 (burst 4 each) alternate: 0-2, 2-4, 4-6, 6-8.
        result = run_mlfq(
            [Process("P1", 0, 4), Process("P2", 0, 4)],
            MLFQConfig(quanta=(2,), aging_threshold=None),
            horizon=20,
        )
        self.assertEqual(
            spans(result), [(0, 2, "P1"), (2, 4, "P2"), (4, 6, "P1"), (6, 8, "P2")]
        )
        self.assertEqual(result.metrics.demotions, 0)
        self.assertEqual(result.metrics.context_switches, 3)

    def test_aging_removes_long_starvation(self):
        # L (burst 4) is demoted at t=1. Short processes S1..S6 keep queue 0 busy.
        processes = [Process("L", 0, 4)] + [Process(f"S{i}", i, 1) for i in range(1, 7)]
        without = run_mlfq(processes, MLFQConfig(quanta=(1, 4), aging_threshold=None))
        with_aging = run_mlfq(processes, MLFQConfig(quanta=(1, 4), aging_threshold=3))

        self.assertEqual(job(without, "L").longest_wait, 6)
        self.assertEqual(job(with_aging, "L").longest_wait, 3)
        self.assertGreaterEqual(with_aging.metrics.promotions, 1)
        # Aging changes when L waits, not the total it waits.
        self.assertEqual(job(without, "L").waiting, job(with_aging, "L").waiting)

    def test_promotion_event_is_logged(self):
        processes = [Process("L", 0, 4)] + [Process(f"S{i}", i, 1) for i in range(1, 7)]
        result = run_mlfq(processes, MLFQConfig(quanta=(1, 4), aging_threshold=3))
        promotions = [e for e in result.events if e.kind == EventKind.PROMOTE]
        self.assertTrue(promotions)
        self.assertEqual(promotions[0].job_id, "L")
        self.assertIn("promoted from queue 1 to queue 0", promotions[0].message)

    def test_queue_snapshot_shows_waiting_processes(self):
        result = run_mlfq(
            [Process("P1", 0, 5), Process("P2", 1, 2)],
            MLFQConfig(quanta=(2, 4), aging_threshold=None),
            horizon=50,
        )
        snapshot = result.queue_snapshots[1]
        self.assertEqual(snapshot["running"], "P1")
        self.assertEqual(snapshot["queues"][0], ["P2"])


class SimultaneousReleaseTests(unittest.TestCase):
    """Equal deadlines, equal priorities and simultaneous releases are deterministic.

    Expected timelines are worked out by hand from the tie-breaking rules.
    """

    def test_edf_equal_deadlines_follow_declaration_order(self):
        # Both released at t=0 with deadline 4. Ties fall to admission order.
        ab = run_edf([Task("A", execution=2, deadline=4), Task("B", execution=2, deadline=4)], horizon=4)
        ba = run_edf([Task("B", execution=2, deadline=4), Task("A", execution=2, deadline=4)], horizon=4)
        self.assertEqual(spans(ab), [(0, 2, "A#1"), (2, 4, "B#1")])
        self.assertEqual(spans(ba), [(0, 2, "B#1"), (2, 4, "A#1")])

    def test_rms_simultaneous_release_runs_shorter_period_first(self):
        # A is declared first but has the longer period (8), so B (period 4) wins at t=0.
        tasks = [Task("A", execution=2, period=8), Task("B", execution=1, period=4)]
        result = run_rms(tasks, horizon=5)
        self.assertEqual(
            spans(result),
            [(0, 1, "B#1"), (1, 3, "A#1"), (3, 4, None), (4, 5, "B#2")],
        )

    def test_mlfq_simultaneous_arrivals_join_queue_in_declaration_order(self):
        # Both processes arrive at t=0 and enter queue 0. P1 is declared first.
        config = MLFQConfig(quanta=(2, 4), aging_threshold=None)
        p1_first = run_mlfq([Process("P1", 0, 2), Process("P2", 0, 2)], config)
        p2_first = run_mlfq([Process("P2", 0, 2), Process("P1", 0, 2)], config)
        self.assertEqual(spans(p1_first), [(0, 2, "P1"), (2, 4, "P2")])
        self.assertEqual(spans(p2_first), [(0, 2, "P2"), (2, 4, "P1")])


if __name__ == "__main__":
    unittest.main()
