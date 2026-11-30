import builtins
import csv
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from unittest.mock import patch

import reminders
import storage


class ReminderManagementTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_get_file_path = storage.get_file_path
        self.test_paths = {
            "patients": os.path.join(self.temp_dir.name, "patients.csv"),
            "medications": os.path.join(self.temp_dir.name, "medications.csv"),
            "reminders": os.path.join(self.temp_dir.name, "reminders.csv"),
        }
        storage.get_file_path = lambda name: self.test_paths.get(
            name, self.original_get_file_path(name)
        )
        self.write_rows("patients", [
            {
                "patient_id": "1",
                "name": "Patient One",
                "date_of_birth": "1980-01-01",
                "phone": "555-0001",
                "address": "Address One",
            },
            {
                "patient_id": "2",
                "name": "Patient Two",
                "date_of_birth": "1982-02-02",
                "phone": "555-0002",
                "address": "Address Two",
            },
        ])
        self.write_rows("medications", [
            {
                "medication_id": "11",
                "patient_id": "1",
                "name": "Alpha Medicine",
                "dosage": "10 mg",
                "frequency": "once daily",
                "start_date": "2026-01-01",
                "end_date": "",
            },
            {
                "medication_id": "22",
                "patient_id": "2",
                "name": "Beta Medicine",
                "dosage": "5 mg",
                "frequency": "once daily",
                "start_date": "2026-01-01",
                "end_date": "",
            },
        ])
        self.write_rows("reminders", [])

    def tearDown(self):
        storage.get_file_path = self.original_get_file_path
        self.temp_dir.cleanup()

    def write_rows(self, dataset, rows):
        path = self.test_paths[dataset]
        headers = storage.SCHEMAS[dataset]["headers"]
        with open(path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)

    def read_rows(self, dataset):
        with open(self.test_paths[dataset], "r", newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    def add_sample_reminders(self):
        self.write_rows("reminders", [
            {
                "reminder_id": "31",
                "patient_id": "1",
                "medication_id": "11",
                "reminder_time": "09:00",
                "status": "Pending",
            },
            {
                "reminder_id": "32",
                "patient_id": "2",
                "medication_id": "22",
                "reminder_time": "10:00",
                "status": "Pending",
            },
        ])

    def test_add_reminder_retries_nonexistent_patient(self):
        answers = ["404", "1", "11", "09:15"]
        with patch.object(builtins, "input", side_effect=answers):
            output = StringIO()
            with redirect_stdout(output):
                result = reminders.add_reminder()

        self.assertTrue(result)
        self.assertIn("Reminder 1 added.", output.getvalue())
        records = self.read_rows("reminders")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["patient_id"], "1")
        self.assertEqual(records[0]["medication_id"], "11")
        self.assertEqual(records[0]["reminder_time"], "09:15")
        self.assertEqual(records[0]["status"], "Pending")

    def test_add_rejects_nonexistent_and_unassociated_medication_and_invalid_time(self):
        answers = ["1", "404", "22", "11", "25:30", "09:15"]
        output = StringIO()
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(output):
                result = reminders.add_reminder()

        self.assertTrue(result)
        self.assertIn("Invalid medication id", output.getvalue())
        self.assertIn("Invalid reminder time", output.getvalue())
        record = self.read_rows("reminders")[0]
        self.assertEqual(record["patient_id"], "1")
        self.assertEqual(record["medication_id"], "11")
        self.assertEqual(record["reminder_time"], "09:15")

    def test_add_patient_without_medication_does_not_save(self):
        self.write_rows("medications", [])
        with patch.object(builtins, "input", return_value="1"):
            with redirect_stdout(StringIO()):
                result = reminders.add_reminder()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("reminders"), [])

    def test_view_reminders_returns_and_displays_all_records(self):
        self.add_sample_reminders()
        output = StringIO()
        with redirect_stdout(output):
            records = reminders.view_reminders()

        self.assertEqual(len(records), 2)
        self.assertIn("Reminder ID: 31", output.getvalue())

    def test_view_reminders_handles_empty_list_without_waiting_for_input(self):
        output = StringIO()
        with redirect_stdout(output):
            records = reminders.view_reminders()

        self.assertEqual(records, [])
        self.assertIn("No reminders found.", output.getvalue())

    def test_view_reminders_includes_completed_records(self):
        self.write_rows("reminders", [
            {
                "reminder_id": "31",
                "patient_id": "1",
                "medication_id": "11",
                "reminder_time": "09:00",
                "status": "Completed",
            },
        ])
        output = StringIO()
        with redirect_stdout(output):
            records = reminders.view_reminders()

        self.assertEqual([row["reminder_id"] for row in records], ["31"])
        self.assertIn("Status: Completed", output.getvalue())

    def test_search_reminder_by_reminder_patient_medication_and_name(self):
        self.add_sample_reminders()
        for query, expected_id in (
            ("31", "31"),
            ("2", "32"),
            ("11", "31"),
            ("beta", "32"),
        ):
            with patch.object(builtins, "input", return_value=query):
                with redirect_stdout(StringIO()):
                    matches = reminders.search_reminder()
            self.assertEqual([row["reminder_id"] for row in matches], [expected_id])

    def test_update_reminder_reassigns_patient_and_matching_medication(self):
        self.add_sample_reminders()
        answers = ["31", "2", "22", "10:30", "Pending"]
        with patch.object(builtins, "input", side_effect=answers):
            output = StringIO()
            with redirect_stdout(output):
                result = reminders.update_reminder()

        self.assertTrue(result)
        self.assertIn("Reminder 31 updated.", output.getvalue())
        record = self.read_rows("reminders")[0]
        self.assertEqual(record["patient_id"], "2")
        self.assertEqual(record["medication_id"], "22")
        self.assertEqual(record["reminder_time"], "10:30")

    def test_update_reminder_rejects_medication_for_other_patient(self):
        self.add_sample_reminders()
        answers = ["31", "2", "11", "22", "10:30", "Pending"]
        output = StringIO()
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(output):
                result = reminders.update_reminder()

        self.assertTrue(result)
        self.assertIn("Invalid medication id", output.getvalue())
        record = self.read_rows("reminders")[0]
        self.assertEqual(record["patient_id"], "2")
        self.assertEqual(record["medication_id"], "22")

    def test_update_missing_reminder_returns_false(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = reminders.update_reminder()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("reminders"), [])

    def test_delete_reminder_requires_confirmation(self):
        self.add_sample_reminders()
        with patch.object(builtins, "input", side_effect=["31", "n"]):
            with redirect_stdout(StringIO()):
                result = reminders.delete_reminder()

        self.assertFalse(result)
        self.assertEqual(len(self.read_rows("reminders")), 2)

    def test_delete_reminder_after_confirmation(self):
        self.add_sample_reminders()
        with patch.object(builtins, "input", side_effect=["31", "y"]):
            output = StringIO()
            with redirect_stdout(output):
                result = reminders.delete_reminder()

        self.assertTrue(result)
        self.assertIn("Reminder 31 deleted.", output.getvalue())
        self.assertEqual(
            [row["reminder_id"] for row in self.read_rows("reminders")],
            ["32"],
        )

    def test_delete_missing_reminder_returns_false(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = reminders.delete_reminder()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("reminders"), [])

    def test_check_due_reminders_uses_supplied_local_datetime(self):
        self.write_rows("reminders", [
            {
                "reminder_id": "41",
                "patient_id": "1",
                "medication_id": "11",
                "reminder_time": "11:59",
                "status": "Pending",
            },
            {
                "reminder_id": "42",
                "patient_id": "1",
                "medication_id": "11",
                "reminder_time": "12:00",
                "status": "Pending",
            },
            {
                "reminder_id": "43",
                "patient_id": "1",
                "medication_id": "11",
                "reminder_time": "12:01",
                "status": "Pending",
            },
            {
                "reminder_id": "44",
                "patient_id": "1",
                "medication_id": "11",
                "reminder_time": "25:00",
                "status": "Pending",
            },
            {
                "reminder_id": "45",
                "patient_id": "1",
                "medication_id": "11",
                "reminder_time": "11:00",
                "status": "Completed",
            },
        ])
        output = StringIO()
        with redirect_stdout(output):
            due = reminders.check_due_reminders(datetime(2026, 6, 1, 12, 0))

        self.assertEqual([row["reminder_id"] for row in due], ["41", "42"])
        self.assertIn("invalid reminder time '25:00'", output.getvalue())

    def test_check_due_reminders_accepts_no_datetime_argument(self):
        self.write_rows("reminders", [])
        with patch(
            "reminders._current_datetime",
            return_value=datetime(2026, 6, 1, 12, 0),
        ):
            output = StringIO()
            with redirect_stdout(output):
                due = reminders.check_due_reminders()

        self.assertEqual(due, [])
        self.assertIn("No reminders are due.", output.getvalue())


if __name__ == "__main__":
    unittest.main()
