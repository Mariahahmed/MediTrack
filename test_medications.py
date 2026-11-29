import builtins
import csv
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import medications
import storage


class MedicationManagementTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_get_file_path = storage.get_file_path
        self.test_paths = {
            "patients": os.path.join(self.temp_dir.name, "patients.csv"),
            "medications": os.path.join(self.temp_dir.name, "medications.csv"),
        }
        storage.get_file_path = lambda name: self.test_paths.get(
            name, self.original_get_file_path(name)
        )
        self.write_rows("patients", [
            {
                "patient_id": "1",
                "name": "Test Patient",
                "date_of_birth": "1985-03-21",
                "phone": "555-1234",
                "address": "Test address",
            }
        ])
        self.write_rows("medications", [])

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

    def add_sample_medication(self):
        self.write_rows("medications", [
            {
                "medication_id": "7",
                "patient_id": "1",
                "name": "Example Medicine",
                "dosage": "10 mg",
                "frequency": "once daily",
                "start_date": "2026-01-01",
                "end_date": "",
            }
        ])

    def test_add_medication_retries_invalid_patient_dosage_and_date(self):
        answers = [
            "999", "1",
            "Example Medicine",
            "0", "10 mg",
            "once daily",
            "2026-02-30", "2026-01-01",
            "",
        ]
        with patch.object(builtins, "input", side_effect=answers):
            output = StringIO()
            with redirect_stdout(output):
                result = medications.add_medication()

        self.assertTrue(result)
        self.assertIn("Medication 1 added.", output.getvalue())
        records = self.read_rows("medications")
        self.assertEqual(len(records), 1)
        self.assertEqual(
            records[0],
            {
                "medication_id": "1",
                "patient_id": "1",
                "name": "Example Medicine",
                "dosage": "10 mg",
                "frequency": "once daily",
                "start_date": "2026-01-01",
                "end_date": "",
            },
        )

    def test_add_medication_without_patients_does_not_save(self):
        self.write_rows("patients", [])
        with patch.object(builtins, "input") as mocked_input:
            with redirect_stdout(StringIO()):
                result = medications.add_medication()

        self.assertFalse(result)
        mocked_input.assert_not_called()
        self.assertEqual(self.read_rows("medications"), [])

    def test_view_medications_returns_and_displays_all_records(self):
        self.add_sample_medication()
        output = StringIO()
        with redirect_stdout(output):
            records = medications.view_medications()

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "Example Medicine")
        self.assertIn("Example Medicine", output.getvalue())

    def test_search_medication_matches_id_name_and_patient_id(self):
        self.add_sample_medication()
        for query in ("7", "example", "1"):
            with patch.object(builtins, "input", return_value=query):
                with redirect_stdout(StringIO()):
                    matches = medications.search_medication()
            self.assertEqual(len(matches), 1)
            self.assertEqual(matches[0]["medication_id"], "7")

    def test_search_medication_with_blank_query_returns_no_matches(self):
        with patch.object(builtins, "input", return_value=""):
            with redirect_stdout(StringIO()):
                matches = medications.search_medication()

        self.assertEqual(matches, [])

    def test_update_medication_keeps_blank_fields_and_saves_changes(self):
        self.add_sample_medication()
        answers = ["7", "", "", "12.5 mg", "", "", ""]
        with patch.object(builtins, "input", side_effect=answers):
            output = StringIO()
            with redirect_stdout(output):
                result = medications.update_medication()

        self.assertTrue(result)
        self.assertIn("Medication 7 updated.", output.getvalue())
        record = self.read_rows("medications")[0]
        self.assertEqual(record["dosage"], "12.5 mg")
        self.assertEqual(record["name"], "Example Medicine")
        self.assertEqual(record["patient_id"], "1")

    def test_update_missing_medication_returns_false_without_saving(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = medications.update_medication()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("medications"), [])

    def test_delete_medication_requires_confirmation(self):
        self.add_sample_medication()
        with patch.object(builtins, "input", side_effect=["7", "n"]):
            with redirect_stdout(StringIO()):
                result = medications.delete_medication()

        self.assertFalse(result)
        self.assertEqual(len(self.read_rows("medications")), 1)

    def test_delete_medication_after_confirmation(self):
        self.add_sample_medication()
        with patch.object(builtins, "input", side_effect=["7", "y"]):
            output = StringIO()
            with redirect_stdout(output):
                result = medications.delete_medication()

        self.assertTrue(result)
        self.assertIn("Medication 7 deleted.", output.getvalue())
        self.assertEqual(self.read_rows("medications"), [])

    def test_delete_missing_medication_returns_false(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = medications.delete_medication()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("medications"), [])


if __name__ == "__main__":
    unittest.main()
