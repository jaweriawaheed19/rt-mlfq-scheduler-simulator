"""Sample workloads: golden-output comparison and documented expectations.

Every JSON file in ``samples/input`` is run through the same engine the web
interface uses. The CSV output is compared with the stored expected output in
``tests/expected``. A second group of tests checks facts that are stated in
each scenario's description, derived by hand rather than from program output.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

from scheduler_lab.validation import ValidationError

ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = ROOT / "samples" / "input"
EXPECTED_DIR = ROOT / "tests" / "expected"

_spec = importlib.util.spec_from_file_location("run_workload", ROOT / "scripts" / "run_workload.py")
run_workload = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_workload)


def _run(name: str, algorithm: str):
    workload = run_workload.load_workload(INPUT_DIR / f"{name}.json")
    return run_workload.run_workload(workload, algorithm)


class GoldenOutputTests(unittest.TestCase):
    """Generated CSV files must match the stored expected files exactly."""

    def test_every_sample_matches_expected_output(self):
        inputs = sorted(INPUT_DIR.glob("*.json"))
        self.assertTrue(inputs, "no sample inputs found")
        checked = 0
        for path in inputs:
            workload = run_workload.load_workload(path)
            for algorithm in workload["algorithms"]:
                try:
                    result = run_workload.run_workload(workload, algorithm)
                except ValidationError:
                    continue  # rejected workloads produce no output files
                with tempfile.TemporaryDirectory() as tmp:
                    run_workload.write_outputs(result, Path(tmp), algorithm)
                    for kind in ("metrics", "jobs", "events"):
                        name = f"{algorithm}_{kind}.csv"
                        with self.subTest(sample=path.stem, file=name):
                            actual = (Path(tmp) / name).read_text(encoding="utf-8")
                            expected = (EXPECTED_DIR / path.stem / name).read_text(encoding="utf-8")
                            self.assertEqual(actual, expected)
                checked += 1
        self.assertGreaterEqual(checked, 10)


class DocumentedExpectationTests(unittest.TestCase):
    """Facts stated in the scenario descriptions, checked independently."""

    def test_schedulable_set_meets_all_deadlines_under_both_algorithms(self):
        for algorithm in ("EDF", "RMS"):
            with self.subTest(algorithm=algorithm):
                self.assertEqual(_run("rt_schedulable", algorithm).metrics.deadline_misses, 0)

    def test_edf_meets_deadlines_where_rms_misses(self):
        self.assertEqual(_run("rt_edf_wins", "EDF").metrics.deadline_misses, 0)
        rms = _run("rt_edf_wins", "RMS")
        self.assertGreaterEqual(rms.metrics.deadline_misses, 1)
        # T2's first job (deadline 7) completes at t=8 under RMS.
        first_t2 = next(job for job in rms.jobs if job.job_id == "T2#1")
        self.assertEqual(first_t2.completion, 8)

    def test_overloaded_set_misses_under_both_algorithms(self):
        for algorithm in ("EDF", "RMS"):
            with self.subTest(algorithm=algorithm):
                self.assertGreater(_run("rt_overloaded", algorithm).metrics.deadline_misses, 0)

    def test_edf_preempts_for_earlier_deadline(self):
        result = _run("rt_aperiodic", "EDF")
        timeline = [(i.start, i.end, i.job_id) for i in result.intervals if i.job_id]
        self.assertEqual(timeline, [(0, 1, "A#1"), (1, 3, "B#1"), (3, 6, "A#1")])

    def test_rms_rejects_aperiodic_tasks(self):
        with self.assertRaises(ValidationError):
            _run("rt_aperiodic", "RMS")

    def test_mlfq_demotes_cpu_bound_process(self):
        result = _run("mlfq_demotion", "MLFQ")
        self.assertEqual(result.metrics.promotions, 0)
        self.assertGreaterEqual(result.metrics.demotions, 1)
        # P2 arrives at t=1 in the top queue and runs once P1's first quantum ends.
        self.assertEqual([(i.start, i.end, i.job_id) for i in result.intervals][:2], [(0, 2, "P1"), (2, 4, "P2")])

    def test_aging_bounds_the_wait_of_the_long_process(self):
        without = _run("mlfq_starvation_no_aging", "MLFQ")
        with_aging = _run("mlfq_starvation_aging", "MLFQ")
        self.assertEqual(without.metrics.longest_wait, 6)
        self.assertLessEqual(with_aging.metrics.longest_wait, 3)
        self.assertGreater(with_aging.metrics.promotions, 0)


class CommandLineTests(unittest.TestCase):
    def test_script_runs_and_writes_csv_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = run_workload.main([str(INPUT_DIR / "mlfq_mixed.json"), "--out", tmp])
            self.assertIn("mlfq_mixed / MLFQ", buffer.getvalue())
            self.assertEqual(code, 0)
            self.assertTrue((Path(tmp) / "mlfq_mixed" / "MLFQ_metrics.csv").exists())


if __name__ == "__main__":
    unittest.main()
