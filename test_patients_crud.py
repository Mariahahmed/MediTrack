import csv
import os
import tempfile
import builtins
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

import storage
import patients


def run_test(name, test_function):
    try:
        test_function()
        print(f"PASS - {name}")
        return True
    except Exception as error:
        print(f"FAIL - {name}: {error}")
        return False


def main():
    original_get_file_path = storage.get_file_path
    results = []

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            test_file = os.path.join(temp_dir, "patients.csv")

            # Create an isolated CSV file with the correct headers.
            with open(test_file, "w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=storage.SCHEMAS["patients"]["headers"]
                )
                writer.writeheader()

            # Redirect all patient storage operations to the temporary file.
            storage.get_file_path = lambda name: (
                test_file if name == "patients"
                else original_get_file_path(name)
            )

            def read_test_records():
                with open(test_file, "r", newline="", encoding="utf-8") as file:
                    return list(csv.DictReader(file))

            def test_add():
                answers = [
                    "Test Patient",
                    "1985-03-21",
                    "+967 777 123 456",
                    "Sanaa"
                ]
                with patch.object(builtins, "input", side_effect=answers):
                    output = StringIO()
                    with redirect_stdout(output):
                        result = patients.add_patient()

                records = read_test_records()
                assert result is True, "add_patient did not return True"
                assert "Patient 1 added." in output.getvalue()
                assert len(records) == 1, "Patient was not saved"
                assert records[0]["name"] == "Test Patient"
                assert records[0]["patient_id"] == "1"

            def test_view():
                with redirect_stdout(StringIO()):
                    records = patients.view_patients()

                assert len(records) == 1
                assert records[0]["name"] == "Test Patient"

            def test_search():
                with patch.object(
                    builtins, "input", side_effect=["Test Patient"]
                ):
                    with redirect_stdout(StringIO()):
                        matches = patients.search_patient()

                assert len(matches) == 1
                assert matches[0]["patient_id"] == "1"

            def test_update():
                answers = [
                    "1",
                    "",
                    "",
                    "",
                    "New Address"
                ]
                with patch.object(builtins, "input", side_effect=answers):
                    output = StringIO()
                    with redirect_stdout(output):
                        result = patients.update_patient()

                records = read_test_records()
                assert result is True
                assert "Patient 1 updated." in output.getvalue()
                assert records[0]["name"] == "Test Patient"
                assert records[0]["address"] == "New Address"

            def test_delete():
                answers = ["1", "y"]
                with patch.object(builtins, "input", side_effect=answers):
                    output = StringIO()
                    with redirect_stdout(output):
                        result = patients.delete_patient()

                records = read_test_records()
                assert result is True
                assert "Patient 1 deleted." in output.getvalue()
                assert len(records) == 0, "Patient was not deleted"

            print("Starting patient CRUD tests...\n")

            tests = [
                ("Add patient", test_add),
                ("View patients", test_view),
                ("Search patient", test_search),
                ("Update patient", test_update),
                ("Delete patient", test_delete),
            ]

            for name, test_function in tests:
                results.append(run_test(name, test_function))

    finally:
        storage.get_file_path = original_get_file_path

    passed = sum(results)
    total = len(results)

    print(f"\n{passed}/{total} CRUD tests passed.")

    if passed == total:
        print("All patient CRUD operations passed.")
    else:
        print("Some patient CRUD operations need attention.")


if __name__ == "__main__":
    main()