import builtins
import csv
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import refills
import storage


class RefillMonitoringTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_get_file_path = storage.get_file_path
        self.test_paths = {
            "patients": os.path.join(self.temp_dir.name, "patients.csv"),
            "medications": os.path.join(self.temp_dir.name, "medications.csv"),
            "refills": os.path.join(self.temp_dir.name, "refills.csv"),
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
        self.write_rows("refills", [])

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

    def add_sample_refills(self):
        self.write_rows("refills", [
            {
                "refill_id": "31",
                "patient_id": "1",
                "medication_id": "11",
                "quantity_remaining": "5",
                "refill_threshold": "10",
                "last_refill_date": "2026-02-01",
            },
            {
                "refill_id": "32",
                "patient_id": "2",
                "medication_id": "22",
                "quantity_remaining": "20",
                "refill_threshold": "5",
                "last_refill_date": "2026-02-01",
            },
        ])

    def test_add_refill_retries_invalid_patient_and_numeric_values(self):
        answers = [
            "404", "1",
            "11",
            "-1", "3.5",
            "NaN", "5",
            "2026-02-30", "2026-02-01",
        ]
        output = StringIO()
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(output):
                result = refills.add_refill()

        self.assertTrue(result)
        self.assertIn("Refill record 1 added.", output.getvalue())
        self.assertIn("Invalid patient id", output.getvalue())
        self.assertIn("Invalid quantity remaining", output.getvalue())
        self.assertIn("Invalid refill threshold", output.getvalue())
        self.assertIn("Invalid last refill date", output.getvalue())
        record = self.read_rows("refills")[0]
        self.assertEqual(
            record,
            {
                "refill_id": "1",
                "patient_id": "1",
                "medication_id": "11",
                "quantity_remaining": "3.5",
                "refill_threshold": "5",
                "last_refill_date": "2026-02-01",
            },
        )

    def test_add_refill_rejects_nonexistent_and_unassociated_medication(self):
        answers = ["1", "404", "22", "11", "3", "5", "2026-02-01"]
        output = StringIO()
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(output):
                result = refills.add_refill()

        self.assertTrue(result)
        self.assertIn("Invalid medication id", output.getvalue())
        record = self.read_rows("refills")[0]
        self.assertEqual(record["patient_id"], "1")
        self.assertEqual(record["medication_id"], "11")

    def test_add_refill_when_patient_has_no_medication_does_not_save(self):
        self.write_rows("medications", [])
        with patch.object(builtins, "input", return_value="1"):
            with redirect_stdout(StringIO()):
                result = refills.add_refill()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("refills"), [])

    def test_view_refills_returns_and_displays_all_records(self):
        self.add_sample_refills()
        output = StringIO()
        with redirect_stdout(output):
            records = refills.view_refills()

        self.assertEqual(len(records), 2)
        self.assertIn("Refill ID: 31", output.getvalue())

    def test_search_refill_by_refill_patient_medication_and_name(self):
        self.add_sample_refills()
        for query, expected_id in (
            ("31", "31"),
            ("2", "32"),
            ("11", "31"),
            ("beta", "32"),
        ):
            with patch.object(builtins, "input", return_value=query):
                with redirect_stdout(StringIO()):
                    matches = refills.search_refill()
            self.assertEqual([row["refill_id"] for row in matches], [expected_id])

    def test_update_refill_reassigns_patient_and_matching_medication(self):
        self.add_sample_refills()
        answers = ["31", "2", "22", "2.5", "4", "2026-03-01"]
        with patch.object(builtins, "input", side_effect=answers):
            output = StringIO()
            with redirect_stdout(output):
                result = refills.update_refill()

        self.assertTrue(result)
        self.assertIn("Refill record 31 updated.", output.getvalue())
        record = self.read_rows("refills")[0]
        self.assertEqual(record["patient_id"], "2")
        self.assertEqual(record["medication_id"], "22")
        self.assertEqual(record["quantity_remaining"], "2.5")
        self.assertEqual(record["refill_threshold"], "4")
        self.assertEqual(record["last_refill_date"], "2026-03-01")

    def test_update_refill_rejects_medication_for_other_patient(self):
        self.add_sample_refills()
        answers = ["31", "2", "11", "22", "2.5", "4", "2026-03-01"]
        output = StringIO()
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(output):
                result = refills.update_refill()

        self.assertTrue(result)
        self.assertIn("Invalid medication id", output.getvalue())
        record = self.read_rows("refills")[0]
        self.assertEqual(record["patient_id"], "2")
        self.assertEqual(record["medication_id"], "22")

    def test_update_refill_requires_existing_patient_when_old_patient_is_missing(self):
        self.add_sample_refills()
        self.write_rows("patients", [
            {
                "patient_id": "2",
                "name": "Patient Two",
                "date_of_birth": "1982-02-02",
                "phone": "555-0002",
                "address": "Address Two",
            }
        ])
        answers = ["31", "1", "2", "22", "", "", "", ""]
        with patch.object(builtins, "input", side_effect=answers):
            with redirect_stdout(StringIO()):
                result = refills.update_refill()

        self.assertTrue(result)
        record = self.read_rows("refills")[0]
        self.assertEqual(record["patient_id"], "2")
        self.assertEqual(record["medication_id"], "22")

    def test_update_missing_refill_returns_false(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = refills.update_refill()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("refills"), [])

    def test_delete_refill_requires_confirmation(self):
        self.add_sample_refills()
        with patch.object(builtins, "input", side_effect=["31", "n"]):
            with redirect_stdout(StringIO()):
                result = refills.delete_refill()

        self.assertFalse(result)
        self.assertEqual(len(self.read_rows("refills")), 2)

    def test_delete_refill_after_confirmation(self):
        self.add_sample_refills()
        with patch.object(builtins, "input", side_effect=["31", "y"]):
            output = StringIO()
            with redirect_stdout(output):
                result = refills.delete_refill()

        self.assertTrue(result)
        self.assertIn("Refill record 31 deleted.", output.getvalue())
        self.assertEqual(
            [row["refill_id"] for row in self.read_rows("refills")],
            ["32"],
        )

    def test_delete_missing_refill_returns_false(self):
        with patch.object(builtins, "input", return_value="404"):
            with redirect_stdout(StringIO()):
                result = refills.delete_refill()

        self.assertFalse(result)
        self.assertEqual(self.read_rows("refills"), [])

    def test_check_low_supply_uses_latest_entry_per_medication(self):
        self.write_rows("refills", [
            {
                "refill_id": "41",
                "patient_id": "1",
                "medication_id": "11",
                "quantity_remaining": "1",
                "refill_threshold": "5",
                "last_refill_date": "2026-01-01",
            },
            {
                "refill_id": "42",
                "patient_id": "1",
                "medication_id": "11",
                "quantity_remaining": "8",
                "refill_threshold": "5",
                "last_refill_date": "2026-02-01",
            },
            {
                "refill_id": "43",
                "patient_id": "2",
                "medication_id": "22",
                "quantity_remaining": "2.5",
                "refill_threshold": "3",
                "last_refill_date": "2026-02-01",
            },
        ])
        output = StringIO()
        with redirect_stdout(output):
            low_supply = refills.check_low_supply()

        self.assertEqual([row["refill_id"] for row in low_supply], ["43"])
        self.assertIn("LOW SUPPLY ALERT", output.getvalue())
        self.assertIn("Beta Medicine", output.getvalue())

    def test_check_low_supply_skips_negative_and_mislinked_records(self):
        self.write_rows("refills", [
            {
                "refill_id": "51",
                "patient_id": "1",
                "medication_id": "11",
                "quantity_remaining": "-1",
                "refill_threshold": "5",
                "last_refill_date": "2026-02-01",
            },
            {
                "refill_id": "52",
                "patient_id": "1",
                "medication_id": "22",
                "quantity_remaining": "1",
                "refill_threshold": "5",
                "last_refill_date": "2026-02-01",
            },
        ])
        output = StringIO()
        with redirect_stdout(output):
            low_supply = refills.check_low_supply()

        self.assertEqual(low_supply, [])
        self.assertIn("not a valid nonnegative number", output.getvalue())
        self.assertIn("patient and medication do not match", output.getvalue())


if __name__ == "__main__":
    unittest.main()
