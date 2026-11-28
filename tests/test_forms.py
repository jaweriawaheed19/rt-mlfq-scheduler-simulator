"""Tests for the editor-to-workload parsing rules (pure Python, no Streamlit)."""

import unittest

import pandas as pd

from scheduler_lab.models import Process, Task
from ui.forms import (
    PROCESS_COLUMNS,
    TASK_COLUMNS,
    build_mlfq_config,
    frame_to_processes,
    frame_to_tasks,
    parse_quanta,
    processes_to_frame,
    tasks_to_frame,
)


def task_frame(rows):
    return pd.DataFrame(rows, columns=TASK_COLUMNS).astype(object)


class TaskParsingTests(unittest.TestCase):
    def test_round_trip(self):
        tasks = [Task("T1", 1, period=4), Task("A", 2, deadline=9, release=3)]
        parsed, errors = frame_to_tasks(tasks_to_frame(tasks))
        self.assertEqual(errors, [])
        self.assertEqual(parsed, tasks)

    def test_blank_rows_are_ignored(self):
        frame = task_frame([["T1", 1, 4, None, None], [None, None, None, None, None]])
        parsed, errors = frame_to_tasks(frame)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(errors, [])

    def test_float_values_from_editor_are_accepted(self):
        # Streamlit's number editor returns floats when a column contains blanks.
        frame = task_frame([["T1", 2.0, 5.0, float("nan"), 0.0]])
        parsed, errors = frame_to_tasks(frame)
        self.assertEqual(errors, [])
        self.assertEqual(parsed[0].execution, 2)
        self.assertEqual(parsed[0].period, 5)
        self.assertIsNone(parsed[0].deadline)

    def test_decimal_is_reported(self):
        frame = task_frame([["T1", 2.5, 5, None, 0]])
        _, errors = frame_to_tasks(frame)
        self.assertTrue(any("whole number" in e for e in errors))

    def test_text_is_reported(self):
        frame = task_frame([["T1", "abc", 5, None, 0]])
        _, errors = frame_to_tasks(frame)
        self.assertTrue(any("whole number" in e for e in errors))

    def test_missing_name_is_reported(self):
        frame = task_frame([[None, 1, 4, None, 0]])
        _, errors = frame_to_tasks(frame)
        self.assertTrue(any("give the task a name" in e for e in errors))

    def test_missing_execution_is_reported(self):
        frame = task_frame([["T1", None, 4, None, 0]])
        _, errors = frame_to_tasks(frame)
        self.assertTrue(any("execution time is required" in e for e in errors))

    def test_names_are_trimmed(self):
        frame = task_frame([["  T1  ", 1, 4, None, 0]])
        parsed, _ = frame_to_tasks(frame)
        self.assertEqual(parsed[0].name, "T1")


class ProcessParsingTests(unittest.TestCase):
    def test_round_trip(self):
        procs = [Process("P1", 0, 5), Process("P2", 2, 3)]
        parsed, errors = frame_to_processes(processes_to_frame(procs))
        self.assertEqual(errors, [])
        self.assertEqual(parsed, procs)

    def test_missing_burst_is_reported(self):
        frame = pd.DataFrame([["P1", 0, None]], columns=PROCESS_COLUMNS).astype(object)
        _, errors = frame_to_processes(frame)
        self.assertTrue(any("CPU burst is required" in e for e in errors))


class QuantaParsingTests(unittest.TestCase):
    def test_valid_list(self):
        self.assertEqual(parse_quanta("2, 4, 8"), ((2, 4, 8), []))

    def test_invalid_entries(self):
        quanta, errors = parse_quanta("2, x")
        self.assertIsNone(quanta)
        self.assertTrue(errors)

    def test_empty_input(self):
        quanta, errors = parse_quanta("  ")
        self.assertIsNone(quanta)
        self.assertTrue(errors)

    def test_config_disables_aging(self):
        config, errors = build_mlfq_config("2,4", aging_enabled=False, aging_threshold=9, promotion_levels=1)
        self.assertEqual(errors, [])
        self.assertIsNone(config.aging_threshold)


if __name__ == "__main__":
    unittest.main()
