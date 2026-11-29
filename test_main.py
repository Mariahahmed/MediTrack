import builtins
import unittest
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from unittest.mock import patch

import main


class MainMenuTests(unittest.TestCase):
    def run_main_with_input(self, answers):
        output = StringIO()
        with patch.object(main.storage, "initialize_storage", return_value=True):
            with patch.object(builtins, "input", side_effect=answers):
                with redirect_stdout(output):
                    result = main.main()
        return result, output.getvalue()

    def test_navigation_to_reports_and_safe_exit(self):
        with patch.object(main.reports, "generate_report") as generate_report:
            result, output = self.run_main_with_input(["6", "1", "0", "0"])

        self.assertTrue(result)
        generate_report.assert_called_once_with()
        self.assertIn("Reports", output)
        self.assertIn("Goodbye.", output)

    def test_main_menu_accepts_ascii_and_arabic_indic_digits(self):
        for section_choice in ("1", "١"):
            with self.subTest(section_choice=section_choice):
                result, output = self.run_main_with_input(
                    [section_choice, "0", "0"]
                )

                self.assertTrue(result)
                self.assertIn("Patient Management", output)
                self.assertNotIn(
                    "Invalid selection. Choose one of the listed sections.",
                    output,
                )

    def test_section_menu_accepts_ascii_and_arabic_indic_digits(self):
        for section_choice, action_choice, back_choice in (
            ("1", "2", "0"),
            ("١", "٢", "٠"),
        ):
            with self.subTest(
                section_choice=section_choice,
                action_choice=action_choice,
                back_choice=back_choice,
            ):
                with patch.object(main.patients, "view_patients") as view_patients:
                    result, output = self.run_main_with_input(
                        [section_choice, action_choice, back_choice, "0"]
                    )

                self.assertTrue(result)
                view_patients.assert_called_once_with()
                self.assertNotIn(
                    "Invalid selection. Choose one of the listed options.",
                    output,
                )

    def test_invalid_main_and_section_choices_do_not_crash(self):
        with patch.object(main.patients, "add_patient") as add_patient:
            result, output = self.run_main_with_input(["invalid", "1", "invalid", "0", "0"])

        self.assertTrue(result)
        self.assertGreaterEqual(output.count("Invalid selection."), 2)
        add_patient.assert_not_called()

    def test_all_menu_actions_dispatch_to_their_module_functions(self):
        mocks = {}
        answers = []
        with ExitStack() as stack:
            for section_number, _, module, actions in main.SECTIONS:
                answers.append(section_number)
                for action_number, (_, function_name) in enumerate(actions, start=1):
                    answers.append(str(action_number))
                    key = (module, function_name)
                    if key not in mocks:
                        mocks[key] = stack.enter_context(
                            patch.object(module, function_name)
                        )
                answers.append("0")
            answers.append("0")

            result, output = self.run_main_with_input(answers)

        self.assertTrue(result)
        self.assertIn("Check review alerts (unavailable: schema limitation)", output)
        for action_mock in mocks.values():
            action_mock.assert_called_once_with()

    def test_end_of_input_exits_safely(self):
        result, output = self.run_main_with_input([EOFError])

        self.assertTrue(result)
        self.assertIn("Input interrupted.", output)
        self.assertIn("Goodbye.", output)

    def test_storage_initialization_failure_stops_before_menu(self):
        output = StringIO()
        with patch.object(main.storage, "initialize_storage", return_value=False):
            with patch.object(builtins, "input") as mocked_input:
                with redirect_stdout(output):
                    result = main.main()

        self.assertFalse(result)
        mocked_input.assert_not_called()
        self.assertIn("Storage could not be initialized", output.getvalue())


if __name__ == "__main__":
    unittest.main()
