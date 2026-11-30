# Lab test scheduling and result recording in data/lab_tests.csv.

import csv
import functools
from datetime import datetime
from decimal import Decimal, InvalidOperation

import storage

DATASET = "lab_tests"


class _Cancelled(Exception):
    """Raised when the user presses Ctrl+C or input ends."""


def _input(prompt):
    """Call input(), turning Ctrl+C or end-of-input into _Cancelled."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        raise _Cancelled() from None


def _cancellable(default):
    """Return a decorator that reports cancellation and returns a default."""

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except _Cancelled:
                print("\nCancelled. No data was changed.", flush=True)
                return default

        return wrapper

    return decorator


def _load_records(dataset):
    """Return schema-shaped rows, or None if the CSV cannot be read safely."""
    headers = storage.SCHEMAS[dataset]["headers"]
    path = storage.get_file_path(dataset)
    try:
        with open(path, "r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != headers:
                print(f"Cannot read {dataset} data: the CSV has an unexpected header.", flush=True)
                return None
            return [
                {header: (row.get(header) or "") for header in headers}
                for row in reader
            ]
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        print(f"Cannot read {dataset} data: {error}", flush=True)
        return None


def _next_id(tests):
    """Return a numeric test ID that is not already in use."""
    taken = {(test.get("test_id") or "").strip() for test in tests}
    number = max(
        (int(value) for value in taken if value.isdecimal()),
        default=0,
    ) + 1
    while str(number) in taken:
        number += 1
    return str(number)


def _find_by_id(tests, test_id):
    """Return the matching lab test, or None."""
    for test in tests:
        if (test.get("test_id") or "").strip() == test_id:
            return test
    return None


def _print_lab_test(test):
    """Print one lab test record on a single line."""
    print(
        f"Test ID: {test.get('test_id') or ''} | "
        f"Patient ID: {test.get('patient_id') or ''} | "
        f"Test: {test.get('test_name') or ''} | "
        f"Scheduled date: {test.get('scheduled_date') or ''} | "
        f"Result: {test.get('result') or ''} | "
        f"Status: {test.get('status') or ''}",
        flush=True,
    )


def _valid_date(value):
    """Return True if value is a real date in YYYY-MM-DD format."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d") == value
    except ValueError:
        return False


def _valid_numeric_result(value):
    """Return True for a finite numeric result."""
    try:
        return Decimal(value).is_finite()
    except (InvalidOperation, TypeError, ValueError):
        return False


def _ask(label, current=None, required=False, validator=None, hint=""):
    """Prompt until a value is valid; blank updates keep the current value."""
    prompt = label
    if current is not None:
        prompt += f" [{current}]"
    prompt += ": "

    while True:
        answer = _input(prompt).strip()
        if not answer:
            if current:
                return current
            if required:
                print(f"{label} is required.", flush=True)
                continue
            return ""
        if validator is not None and not validator(answer):
            print(f"Invalid {label.lower()}. {hint}".strip(), flush=True)
            continue
        return answer


def _patient_ids(patients):
    """Return the non-empty patient IDs in a patient record list."""
    return {
        (patient.get("patient_id") or "").strip()
        for patient in patients
        if (patient.get("patient_id") or "").strip()
    }


@_cancellable(default=False)
def add_lab_test():
    """Schedule a lab test for an existing patient; return True if saved."""
    tests = _load_records(DATASET)
    patients = _load_records("patients")
    if tests is None or patients is None:
        print("Lab test not added. No data was changed.", flush=True)
        return False

    patient_ids = _patient_ids(patients)
    if not patient_ids:
        print("Lab test not added: no existing patients were found.", flush=True)
        return False

    patient_id = _ask(
        "Patient ID",
        required=True,
        validator=lambda value: value in patient_ids,
        hint="Choose an ID from the existing patient records.",
    )
    test_name = _ask("Test name", required=True)
    scheduled_date = _ask(
        "Scheduled date (YYYY-MM-DD)",
        required=True,
        validator=_valid_date,
        hint="Use a real date in YYYY-MM-DD format.",
    )
    test = {
        "test_id": _next_id(tests),
        "patient_id": patient_id,
        "test_name": test_name,
        "scheduled_date": scheduled_date,
        "result": "",
        "status": "Scheduled",
    }
    tests.append(test)

    if storage.save_records(DATASET, tests):
        print(f"Lab test {test['test_id']} scheduled.", flush=True)
        return True
    print("Lab test not saved.", flush=True)
    return False


def view_lab_tests():
    """Print all lab test records and return them as a list."""
    tests = _load_records(DATASET)
    if tests is None:
        return []
    if not tests:
        print("No lab tests found.", flush=True)
        return []
    for test in tests:
        _print_lab_test(test)
    return tests


@_cancellable(default=[])
def search_lab_test():
    """Search by test ID, patient ID, test name, or status."""
    query = _input("Search by test ID, patient ID, test name, or status: ").strip()
    if not query:
        print("Please enter an ID, test name, or status to search for.", flush=True)
        return []

    tests = _load_records(DATASET)
    if tests is None:
        return []

    lowered = query.lower()
    matches = [
        test
        for test in tests
        if (test.get("test_id") or "").strip() == query
        or (test.get("patient_id") or "").strip() == query
        or lowered in (test.get("test_name") or "").lower()
        or lowered in (test.get("status") or "").lower()
    ]
    if not matches:
        print("No matching lab tests found.", flush=True)
    for test in matches:
        _print_lab_test(test)
    return matches


@_cancellable(default=False)
def update_lab_test():
    """Update a scheduled test that does not yet have a recorded result."""
    tests = _load_records(DATASET)
    if tests is None:
        print("Update cancelled. No data was changed.", flush=True)
        return False

    test_id = _input("Test ID to update: ").strip()
    test = _find_by_id(tests, test_id)
    if test is None:
        print(f"No lab test with ID '{test_id}'.", flush=True)
        return False
    if test.get("result") or (
        (test.get("status") or "").strip().lower() != "scheduled"
    ):
        print(f"Lab test {test_id} cannot be changed after result recording.", flush=True)
        return False

    patients = _load_records("patients")
    if patients is None:
        print("Update cancelled. Patient records could not be read.", flush=True)
        return False
    patient_ids = _patient_ids(patients)
    print("Press Enter to keep the current value.", flush=True)
    current_patient_id = (test.get("patient_id") or "").strip()
    if current_patient_id not in patient_ids:
        current_patient_id = None
    patient_id = _ask(
        "Patient ID",
        current=current_patient_id,
        required=True,
        validator=lambda value: value in patient_ids,
        hint="Choose an ID from the existing patient records.",
    )

    test_name = _ask(
        "Test name",
        current=test.get("test_name") or None,
        required=True,
    )
    scheduled_date = _ask(
        "Scheduled date (YYYY-MM-DD)",
        current=test.get("scheduled_date") or None,
        required=True,
        validator=_valid_date,
        hint="Use a real date in YYYY-MM-DD format.",
    )
    test.update({
        "patient_id": patient_id,
        "test_name": test_name,
        "scheduled_date": scheduled_date,
    })

    if storage.save_records(DATASET, tests):
        print(f"Lab test {test_id} updated.", flush=True)
        return True
    print("Update not saved.", flush=True)
    return False


@_cancellable(default=False)
def delete_lab_test():
    """Delete one lab test after confirmation; return True if deleted."""
    tests = _load_records(DATASET)
    if tests is None:
        print("Deletion cancelled. No data was changed.", flush=True)
        return False

    test_id = _input("Test ID to delete: ").strip()
    test = _find_by_id(tests, test_id)
    if test is None:
        print(f"No lab test with ID '{test_id}'.", flush=True)
        return False

    answer = _input(f"Delete lab test {test_id}? [y/N]: ")
    if answer.strip().lower() != "y":
        print("Deletion cancelled.", flush=True)
        return False

    remaining = [record for record in tests if record is not test]
    if storage.save_records(DATASET, remaining):
        print(f"Lab test {test_id} deleted.", flush=True)
        return True
    print("Deletion not saved.", flush=True)
    return False


@_cancellable(default=False)
def record_lab_result():
    """Record a finite numeric result for a scheduled test; return True if saved."""
    tests = _load_records(DATASET)
    if tests is None:
    # Do not interpret laboratory results without clinical review limits.
    # A recorded result does not indicate that medical review is complete.
        print("Result not recorded. No data was changed.", flush=True)
        return False

    test_id = _input("Test ID to record a result for: ").strip()
    test = _find_by_id(tests, test_id)
    if test is None:
        print(f"No lab test with ID '{test_id}'.", flush=True)
        return False
    if (test.get("status") or "").strip().lower() != "scheduled":
        print(f"Lab test {test_id} is not awaiting a result.", flush=True)
        return False

    result = _ask(
        "Numeric result",
        required=True,
        validator=_valid_numeric_result,
        hint="Enter a finite numeric result.",
    )
    test["result"] = result
    test["status"] = "Result recorded"
    if storage.save_records(DATASET, tests):
        print(f"Result recorded for lab test {test_id}.", flush=True)
        return True
    print("Result not saved.", flush=True)
    return False


def check_review_alerts():
    """Report that review alerts cannot be safely evaluated with this schema.

    The CSV has no clinician-configured review limits, reviewer identity, or
    reviewed-state field. Returning None distinguishes unavailable evaluation
    from a successful check that found no alerts.
    """
    print(
        "Review alerts unavailable: lab_tests.csv does not store clinician "
        "review limits, reviewer authorization, or reviewed status. "
        "No results were evaluated.",
        flush=True,
    )
    return None
