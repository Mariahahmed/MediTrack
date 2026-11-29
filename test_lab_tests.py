import builtins
import csv
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import lab_tests
import storage


class LabTestManagementTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_get_file_path = storage.get_file_path
        self.test_paths = {
            "patients": os.path.join(self.temp_dir.name, "patients.csv"),
            "lab_tests": os.path.join(self.temp_dir.name, "lab_tests.csv"),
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
        self.write_rows("lab_tests", [])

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

    def add_sample_tests(self):
        self.write_rows("lab_tests", [
            {
                "test_id": "31",
                "patient_id": "1",
                "test_name": "Blood Panel",
                "scheduled_date": "2026-03-01",
                "result": "",
                "status": "Scheduled",
            },
            {
                "test_id": "32",
                "patient_id": "2",
                "test_name": "Glucose",
                "scheduled_date": "2026-03-02",
                "result": "",
                "status": "Scheduled",
            },
        ])

    def test_add_lab_test_retries_invalid_patient_and_date(self):
        answers = ["404", "1", "Blood Panel", "2026-02-30", "2026-03-01"]
        output = StringIO()
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(output):
                result = lab_tests.add_lab_test()

        self.assertTrue(result)
        self.assertIn("Lab test 1 scheduled.", output.getvalue())
        self.assertIn("Invalid patient id", output.getvalue())
        self.assertIn("Invalid scheduled date", output.getvalue())
        self.assertEqual(
            self.read_rows("lab_tests")[0],
            {
                "test_id": "1",
                "patient_id": "1",
                "test_name": "Blood Panel",
                "scheduled_date": "2026-03-01",
                "result": "",
                "status": "Scheduled",
            },
        )

    def test_add_lab_test_without_patients_does_not_save(self):
        self.write_rows("patients", [])
        with patch.object(builtins, "input") as mocked_input:
            with redirect_stdout(StringIO()):
                result = lab_tests.add_lab_test()

        self.assertFalse(result)
        mocked_input.assert_not_called()
        self.assertEqual(self.read_rows("lab_tests"), [])

    def test_view_lab_tests_returns_and_displays_all_records(self):
        self.add_sample_tests()
        output = StringIO()
        with redirect_stdout(output):
            records = lab_tests.view_lab_tests()

        self.assertEqual(len(records), 2)
        self.assertIn("Test ID: 31", output.getvalue())

    def test_search_lab_test_by_id_patient_name_and_status(self):
        self.add_sample_tests()
        for query, expected_ids in (
            ("31", ["31"]),
            ("2", ["32"]),
            ("glucose", ["32"]),
            ("scheduled", ["31", "32"]),
        ):
            with patch.object(builtins, "input", return_value=query):
                with redirect_stdout(StringIO()):
                    matches = lab_tests.search_lab_test()
            self.assertEqual([row["test_id"] for row in matches], expected_ids)

    def test_update_lab_test_updates_schedule_and_patient(self):
        self.add_sample_tests()
        answers = ["31", "2", "Annual Panel", "2026-04-01"]
        with patch.object(builtins, "input", side_effect=answers):
            output = StringIO()
            with redirect_stdout(output):
                result = lab_tests.update_lab_test()

        self.assertTrue(result)
        self.assertIn("Lab test 31 updated.", output.getvalue())
        record = self.read_rows("lab_tests")[0]
        self.assertEqual(record["patient_id"], "2")
        self.assertEqual(record["test_name"], "Annual Panel")
        self.assertEqual(record["scheduled_date"], "2026-04-01")

    def test_update_lab_test_rejects_invalid_date(self):
        self.add_sample_tests()
        answers = ["31", "", "", "2026-02-30", "2026-04-01"]
        output = StringIO()
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(output):
                result = lab_tests.update_lab_test()

        self.assertTrue(result)
        self.assertIn("Invalid scheduled date", output.getvalue())
        self.assertEqual(self.read_rows("lab_tests")[0]["scheduled_date"], "2026-04-01")

    def test_update_missing_lab_test_returns_false(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = lab_tests.update_lab_test()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("lab_tests"), [])

    def test_delete_lab_test_requires_confirmation(self):
        self.add_sample_tests()
        with patch.object(builtins, "input", side_effect=["31", "n"]):
            with redirect_stdout(StringIO()):
                result = lab_tests.delete_lab_test()

        self.assertFalse(result)
        self.assertEqual(len(self.read_rows("lab_tests")), 2)

    def test_delete_lab_test_after_confirmation(self):
        self.add_sample_tests()
        with patch.object(builtins, "input", side_effect=["31", "y"]):
            output = StringIO()
            with redirect_stdout(output):
                result = lab_tests.delete_lab_test()

        self.assertTrue(result)
        self.assertIn("Lab test 31 deleted.", output.getvalue())
        self.assertEqual(
            [row["test_id"] for row in self.read_rows("lab_tests")],
            ["32"],
        )

    def test_delete_missing_lab_test_returns_false(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = lab_tests.delete_lab_test()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("lab_tests"), [])

    def test_record_lab_result_retries_invalid_numeric_result(self):
        self.add_sample_tests()
        answers = ["31", "NaN", "not numeric", "5.75"]
        output = StringIO()
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(output):
                result = lab_tests.record_lab_result()

        self.assertTrue(result)
        self.assertIn("Invalid numeric result", output.getvalue())
        self.assertIn("Result recorded for lab test 31.", output.getvalue())
        record = self.read_rows("lab_tests")[0]
        self.assertEqual(record["result"], "5.75")
        self.assertEqual(record["status"], "Result recorded")

    def test_record_result_for_missing_test_returns_false(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = lab_tests.record_lab_result()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("lab_tests"), [])

    def test_record_result_does_not_overwrite_an_existing_result(self):
        self.write_rows("lab_tests", [
            {
                "test_id": "41",
                "patient_id": "1",
                "test_name": "Blood Panel",
                "scheduled_date": "2026-03-01",
                "result": "5.0",
                "status": "Result recorded",
            }
        ])
        with patch.object(builtins, "input", return_value="41"):
            with redirect_stdout(StringIO()):
                result = lab_tests.record_lab_result()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("lab_tests")[0]["result"], "5.0")

    def test_update_does_not_change_test_after_result_is_recorded(self):
        self.write_rows("lab_tests", [
            {
                "test_id": "41",
                "patient_id": "1",
                "test_name": "Blood Panel",
                "scheduled_date": "2026-03-01",
                "result": "5.0",
                "status": "Result recorded",
            }
        ])
        with patch.object(builtins, "input", return_value="41"):
            with redirect_stdout(StringIO()):
                result = lab_tests.update_lab_test()

        self.assertFalse(result)
        record = self.read_rows("lab_tests")[0]
        self.assertEqual(record["patient_id"], "1")
        self.assertEqual(record["result"], "5.0")
        self.assertEqual(record["test_name"], "Blood Panel")

    def test_review_alerts_report_missing_limits_and_authorization_support(self):
        self.write_rows("lab_tests", [
            {
                "test_id": "51",
                "patient_id": "1",
                "test_name": "Panel A",
                "scheduled_date": "2026-03-01",
                "result": "4.5",
                "status": "Result recorded",
            },
            {
                "test_id": "52",
                "patient_id": "2",
                "test_name": "Panel B",
                "scheduled_date": "2026-03-02",
                "result": "900",
                "status": "Result recorded",
            },
        ])
        output = StringIO()
        with redirect_stdout(output):
            alerts = lab_tests.check_review_alerts()

        self.assertIsNone(alerts)
        self.assertIn("does not store clinician review limits", output.getvalue())
        self.assertIn("reviewer authorization", output.getvalue())
        self.assertIn("No results were evaluated", output.getvalue())


if __name__ == "__main__":
    unittest.main()
