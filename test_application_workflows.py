import csv
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import lab_tests
import main
import medications
import patients
import refills
import reminders
import storage


class ApplicationWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.paths = {
            name: os.path.join(self.temp_dir.name, schema["file"])
            for name, schema in storage.SCHEMAS.items()
        }
        self.path_patcher = patch.object(
            storage,
            "get_file_path",
            side_effect=lambda name: self.paths[name],
        )
        self.path_patcher.start()
        self.addCleanup(self.path_patcher.stop)
        self.addCleanup(self.temp_dir.cleanup)
        for dataset in storage.SCHEMAS:
            self.write_rows(dataset, [])
        self.write_rows("patients", [self.patient_record()])

    @staticmethod
    def patient_record():
        return {
            "patient_id": "1",
            "name": "Existing Patient",
            "date_of_birth": "1980-01-01",
            "phone": "555-0001",
            "address": "Address One",
        }

    @staticmethod
    def medication_record():
        return {
            "medication_id": "1",
            "patient_id": "1",
            "name": "Example Medicine",
            "dosage": "10 mg",
            "frequency": "once daily",
            "start_date": "2026-01-01",
            "end_date": "",
        }

    def write_rows(self, dataset, rows):
        with open(self.paths[dataset], "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=storage.SCHEMAS[dataset]["headers"],
            )
            writer.writeheader()
            writer.writerows(rows)

    def run_application(self, answers):
        output = StringIO()
        with patch.object(main.storage, "initialize_storage", return_value=True):
            with patch("builtins.input", side_effect=answers):
                with redirect_stdout(output):
                    result = main.main()
        self.assertTrue(result)
        return output.getvalue()

    @staticmethod
    def append_section(answers, section_number, actions):
        answers.append(str(section_number))
        for action_number, values in actions:
            answers.append(str(action_number))
            answers.extend(values)
        answers.append("0")

    def test_complete_crud_workflows_through_main_menus(self):
        answers = []
        self.append_section(
            answers,
            1,
            [
                (1, ["Temporary Patient", "1990-01-01", "555-0002", "Temp Address"]),
                (2, []),
                (3, ["Temporary Patient"]),
                (4, ["2", "", "", "", "Updated Address"]),
                (5, ["2", "y"]),
            ],
        )
        self.append_section(
            answers,
            2,
            [
                (1, ["1", "Example Medicine", "10 mg", "once daily", "2026-01-01", ""]),
                (2, []),
                (3, ["Example Medicine"]),
                (4, ["1", "", "", "12 mg", "", "", ""]),
            ],
        )
        self.append_section(
            answers,
            3,
            [
                (1, ["1", "1", "00:00"]),
                (2, []),
                (3, ["Example Medicine"]),
                (4, ["1", "", "", "00:00", "Pending"]),
                (6, []),
                (5, ["1", "y"]),
                (2, []),
                (3, ["missing reminder"]),
                (6, []),
            ],
        )
        self.append_section(
            answers,
            4,
            [
                (1, ["1", "1", "1", "5", "2026-11-29"]),
                (2, []),
                (3, ["Example Medicine"]),
                (4, ["1", "", "", "2", "", ""]),
                (6, []),
                (5, ["1", "y"]),
                (2, []),
                (3, ["missing refill"]),
                (6, []),
            ],
        )
        self.append_section(
            answers,
            5,
            [
                (1, ["1", "Blood Panel", "2026-11-30"]),
                (2, []),
                (3, ["Blood Panel"]),
                (4, ["1", "", "Annual Panel", "2026-12-01"]),
                (5, ["1", "y"]),
                (1, ["1", "Result Panel", "2026-11-30"]),
                (6, ["1", "5.5"]),
                (2, []),
                (3, ["Result Panel"]),
                (7, []),
                (5, ["1", "y"]),
                (2, []),
                (3, ["missing test"]),
            ],
        )
        self.append_section(
            answers,
            2,
            [
                (5, ["1", "y"]),
                (2, []),
                (3, ["missing medication"]),
            ],
        )
        self.append_section(
            answers,
            1,
            [
                (2, []),
                (3, ["missing patient"]),
                (5, ["1", "y"]),
                (2, []),
                (3, ["missing patient"]),
            ],
        )
        self.append_section(answers, 6, [(1, [])])
        answers.append("0")

        output = self.run_application(answers)

        for message in (
            "Patient 2 added.",
            "Patient 2 updated.",
            "Patient 2 deleted.",
            "Medication 1 added.",
            "Medication 1 updated.",
            "Reminder 1 added.",
            "Reminder 1 updated.",
            "Reminder 1 deleted.",
            "Refill record 1 added.",
            "Refill record 1 updated.",
            "Refill record 1 deleted.",
            "Lab test 1 scheduled.",
            "Lab test 1 updated.",
            "Lab test 1 deleted.",
            "Result recorded for lab test 1.",
            "Medication 1 deleted.",
            "Patient 1 deleted.",
        ):
            self.assertIn(message, output)
            after_message = output.index(message) + len(message)
            next_menu = [
                index
                for marker in ("\n--- ", "\n=== MediTrack Main Menu ===")
                if (index := output.find(marker, after_message)) >= 0
            ]
            self.assertTrue(next_menu)
            self.assertLess(output.index(message), min(next_menu))

        for message in (
            "No patients found.",
            "No matching patients found.",
            "No medications found.",
            "No matching medications found.",
            "No reminders found.",
            "No matching reminders found.",
            "No reminders are due.",
            "No refill records found.",
            "No matching refill records found.",
            "No medications are at or below their refill thresholds.",
            "No lab tests found.",
            "No matching lab tests found.",
            "Review alerts unavailable:",
            "Registered patients: 0",
            "Medications: 0",
            "Pending reminders: 0",
        ):
            self.assertIn(message, output)

        for dataset in storage.SCHEMAS:
            with open(self.paths[dataset], newline="", encoding="utf-8") as file:
                self.assertEqual(list(csv.DictReader(file)), [])

    def test_empty_sections_and_report_return_clear_results(self):
        self.write_rows("patients", [])
        answers = []
        self.append_section(
            answers,
            1,
            [(2, []), (3, ["missing"]), (4, ["9"]), (5, ["9"])],
        )
        self.append_section(
            answers,
            2,
            [(1, []), (2, []), (3, ["missing"]), (4, ["9"]), (5, ["9"])],
        )
        self.append_section(
            answers,
            3,
            [(1, []), (2, []), (3, ["missing"]), (4, ["9"]), (5, ["9"]), (6, [])],
        )
        self.append_section(
            answers,
            4,
            [(1, []), (2, []), (3, ["missing"]), (4, ["9"]), (5, ["9"]), (6, [])],
        )
        self.append_section(
            answers,
            5,
            [
                (1, []),
                (2, []),
                (3, ["missing"]),
                (4, ["9"]),
                (5, ["9"]),
                (6, ["9"]),
                (7, []),
            ],
        )
        self.append_section(answers, 6, [(1, [])])
        answers.append("0")

        output = self.run_application(answers)

        for message in (
            "No patients found.",
            "No matching patients found.",
            "No patient with ID '9'.",
            "Medication not added: no existing patients were found.",
            "No medications found.",
            "No matching medications found.",
            "Reminder not added: no existing patients were found.",
            "No reminders found.",
            "No matching reminders found.",
            "No reminders are due.",
            "Refill not added: no existing patients were found.",
            "No refill records found.",
            "No matching refill records found.",
            "No medications are at or below their refill thresholds.",
            "Lab test not added: no existing patients were found.",
            "No lab tests found.",
            "No matching lab tests found.",
            "No lab test with ID '9'.",
            "Review alerts unavailable:",
            "Registered patients: 0",
            "Medications: 0",
            "Pending reminders: 0",
            "Low-supply refill records: 0",
            "Scheduled lab tests: 0",
            "Completed lab tests: 0",
        ):
            self.assertIn(message, output)

    def test_storage_initialization_repairs_zero_byte_csv_without_overwriting_data(self):
        with tempfile.TemporaryDirectory() as data_dir:
            paths = {
                name: os.path.join(data_dir, schema["file"])
                for name, schema in storage.SCHEMAS.items()
            }
            with open(paths["patients"], "w", encoding="utf-8"):
                pass
            existing_medications = [self.medication_record()]
            with open(paths["medications"], "w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=storage.SCHEMAS["medications"]["headers"],
                )
                writer.writeheader()
                writer.writerows(existing_medications)

            with patch.object(storage, "DATA_DIR", data_dir):
                with patch.object(
                    storage,
                    "get_file_path",
                    side_effect=lambda name: paths[name],
                ):
                    self.assertTrue(storage.initialize_storage())

            with open(paths["patients"], newline="", encoding="utf-8") as file:
                self.assertEqual(
                    next(csv.reader(file)),
                    storage.SCHEMAS["patients"]["headers"],
                )
            with open(paths["medications"], newline="", encoding="utf-8") as file:
                self.assertEqual(
                    list(csv.DictReader(file)),
                    existing_medications,
                )

    def test_failed_saves_never_print_success_messages(self):
        self.write_rows("medications", [self.medication_record()])
        self.write_rows(
            "reminders",
            [{
                "reminder_id": "1",
                "patient_id": "1",
                "medication_id": "1",
                "reminder_time": "09:00",
                "status": "Pending",
            }],
        )
        self.write_rows(
            "refills",
            [{
                "refill_id": "1",
                "patient_id": "1",
                "medication_id": "1",
                "quantity_remaining": "2",
                "refill_threshold": "5",
                "last_refill_date": "2026-01-01",
            }],
        )
        self.write_rows(
            "lab_tests",
            [{
                "test_id": "1",
                "patient_id": "1",
                "test_name": "Panel",
                "scheduled_date": "2026-01-01",
                "result": "",
                "status": "Scheduled",
            }],
        )

        cases = [
            (patients.add_patient, ["New Patient", "1990-01-01", "555-0002", "Address"], "not saved"),
            (patients.update_patient, ["1", "", "", "", ""], "not saved"),
            (patients.delete_patient, ["1", "y"], "not saved"),
            (medications.add_medication, ["1", "New Med", "10 mg", "daily", "2026-01-01", ""], "not saved"),
            (medications.update_medication, ["1", "", "", "", "", "", ""], "not saved"),
            (medications.delete_medication, ["1", "y"], "not saved"),
            (reminders.add_reminder, ["1", "1", "09:30"], "not saved"),
            (reminders.update_reminder, ["1", "", "", "", ""], "not saved"),
            (reminders.delete_reminder, ["1", "y"], "not saved"),
            (refills.add_refill, ["1", "1", "2", "5", "2026-01-01"], "not saved"),
            (refills.update_refill, ["1", "", "", "", "", ""], "not saved"),
            (refills.delete_refill, ["1", "y"], "not saved"),
            (lab_tests.add_lab_test, ["1", "New Panel", "2026-01-01"], "not saved"),
            (lab_tests.update_lab_test, ["1", "", "", ""], "not saved"),
            (lab_tests.delete_lab_test, ["1", "y"], "not saved"),
            (lab_tests.record_lab_result, ["1", "5.0"], "not saved"),
        ]

        for action, inputs, failure_message in cases:
            with self.subTest(action=action.__qualname__):
                output = StringIO()
                with patch("builtins.input", side_effect=inputs):
                    with patch.object(storage, "save_records", return_value=False):
                        with redirect_stdout(output):
                            result = action()
                self.assertFalse(result)
                self.assertIn(failure_message, output.getvalue())
                self.assertNotRegex(
                    output.getvalue(),
                    r"(?:added|updated|deleted|scheduled|Result recorded)",
                )


if __name__ == "__main__":
    unittest.main()
