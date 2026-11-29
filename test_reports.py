import csv
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO

import reports
import storage


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_get_file_path = storage.get_file_path
        self.test_paths = {
            dataset: os.path.join(self.temp_dir.name, f"{dataset}.csv")
            for dataset in reports.DATASETS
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
                "medication_id": "12",
                "patient_id": "1",
                "name": "Beta Medicine",
                "dosage": "5 mg",
                "frequency": "twice daily",
                "start_date": "2026-01-01",
                "end_date": "",
            },
            {
                "medication_id": "22",
                "patient_id": "2",
                "name": "Gamma Medicine",
                "dosage": "2 mg",
                "frequency": "once daily",
                "start_date": "2026-01-01",
                "end_date": "",
            },
        ])
        self.write_rows("reminders", [
            {
                "reminder_id": "1",
                "patient_id": "1",
                "medication_id": "11",
                "reminder_time": "08:00",
                "status": "Pending",
            },
            {
                "reminder_id": "2",
                "patient_id": "1",
                "medication_id": "12",
                "reminder_time": "09:00",
                "status": "pending",
            },
            {
                "reminder_id": "3",
                "patient_id": "2",
                "medication_id": "22",
                "reminder_time": "10:00",
                "status": "Completed",
            },
        ])
        self.write_rows("refills", [
            {
                "refill_id": "41",
                "patient_id": "1",
                "medication_id": "11",
                "quantity_remaining": "2",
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
                "quantity_remaining": "1.5",
                "refill_threshold": "2",
                "last_refill_date": "2026-02-01",
            },
        ])
        self.write_rows("lab_tests", [
            {
                "test_id": "51",
                "patient_id": "1",
                "test_name": "Panel A",
                "scheduled_date": "2026-03-01",
                "result": "",
                "status": "Scheduled",
            },
            {
                "test_id": "52",
                "patient_id": "1",
                "test_name": "Panel B",
                "scheduled_date": "2026-03-02",
                "result": "5.5",
                "status": "Result recorded",
            },
            {
                "test_id": "53",
                "patient_id": "2",
                "test_name": "Panel C",
                "scheduled_date": "2026-03-03",
                "result": "3.2",
                "status": "Completed",
            },
        ])

    def tearDown(self):
        storage.get_file_path = self.original_get_file_path
        self.temp_dir.cleanup()

    def write_rows(self, dataset, rows):
        headers = storage.SCHEMAS[dataset]["headers"]
        with open(self.test_paths[dataset], "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)

    def test_summary_functions_return_expected_counts(self):
        patients = reports._load_records("patients")
        medications = reports._load_records("medications")
        reminders = reports._load_records("reminders")
        refills = reports._load_records("refills")
        lab_tests = reports._load_records("lab_tests")

        self.assertEqual(reports.summarize_patients(patients), {"total": 2})
        self.assertEqual(
            reports.summarize_medications(medications),
            {"total": 3, "by_patient": {"1": 2, "2": 1}},
        )
        pending = reports.summarize_pending_reminders(reminders)
        self.assertEqual(pending["total"], 2)
        self.assertEqual(
            [row["reminder_id"] for row in pending["records"]],
            ["1", "2"],
        )
        low_supply = reports.find_low_supply_refills(refills, medications)
        self.assertEqual([row["refill_id"] for row in low_supply], ["43"])
        self.assertEqual(
            reports.summarize_lab_tests(lab_tests),
            {"scheduled": 1, "completed": 2},
        )

    def test_build_report_aggregates_all_csv_datasets(self):
        report = reports.build_report()

        self.assertIsNotNone(report)
        self.assertEqual(report["patients"]["total"], 2)
        self.assertEqual(report["medications"]["total"], 3)
        self.assertEqual(report["reminders"]["total"], 2)
        self.assertEqual(
            [row["refill_id"] for row in report["low_supply_refills"]],
            ["43"],
        )
        self.assertEqual(report["lab_tests"], {"scheduled": 1, "completed": 2})

    def test_generate_report_prints_summary_and_returns_data(self):
        output = StringIO()
        with redirect_stdout(output):
            report = reports.generate_report()

        self.assertIsNotNone(report)
        self.assertIn("Registered patients: 2", output.getvalue())
        self.assertIn("Pending reminders: 2", output.getvalue())
        self.assertIn("Completed lab tests: 2", output.getvalue())

    def test_find_low_supply_ignores_invalid_and_mislinked_records(self):
        refills = [
            {
                "refill_id": "60",
                "patient_id": "1",
                "medication_id": "11",
                "quantity_remaining": "-1",
                "refill_threshold": "5",
                "last_refill_date": "2026-03-01",
            },
            {
                "refill_id": "61",
                "patient_id": "1",
                "medication_id": "22",
                "quantity_remaining": "1",
                "refill_threshold": "5",
                "last_refill_date": "2026-03-01",
            },
        ]
        output = StringIO()
        with redirect_stdout(output):
            low_supply = reports.find_low_supply_refills(
                refills,
                reports._load_records("medications"),
            )

        self.assertEqual(low_supply, [])
        self.assertIn("not a valid nonnegative number", output.getvalue())
        self.assertIn("patient and medication do not match", output.getvalue())

    def test_build_report_returns_none_when_a_dataset_header_is_invalid(self):
        self.write_rows("refills", [])
        with open(self.test_paths["refills"], "w", encoding="utf-8") as file:
            file.write("wrong,headers\n")
        output = StringIO()
        with redirect_stdout(output):
            report = reports.build_report()

        self.assertIsNone(report)
        self.assertIn("unexpected header", output.getvalue())

    def test_build_report_returns_none_when_a_dataset_is_missing(self):
        os.remove(self.test_paths["lab_tests"])
        output = StringIO()
        with redirect_stdout(output):
            report = reports.build_report()

        self.assertIsNone(report)
        self.assertIn("lab_tests data could not be read", output.getvalue())

    def test_print_report_rejects_invalid_report(self):
        output = StringIO()
        with redirect_stdout(output):
            result = reports.print_report(None)

        self.assertFalse(result)
        self.assertIn("report data is invalid", output.getvalue())


if __name__ == "__main__":
    unittest.main()
