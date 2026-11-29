# Medication management: add, view, search, update, and delete records
# stored in data/medications.csv.

import csv
import functools
import math
import re
from datetime import datetime

import storage

DATASET = "medications"
DOSAGE_PATTERN = re.compile(r"^(\d+(?:\.\d+)?)(?:\s*[A-Za-z%/.-]+)?$")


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


def _next_id(records):
    """Return a numeric medication ID that is not already in use."""
    taken = {(record.get("medication_id") or "").strip() for record in records}
    number = max(
        (int(value) for value in taken if value.isdecimal()),
        default=0,
    ) + 1
    while str(number) in taken:
        number += 1
    return str(number)


def _find_by_id(records, medication_id):
    """Return the matching medication, or None."""
    for record in records:
        if (record.get("medication_id") or "").strip() == medication_id:
            return record
    return None


def _print_medication(record):
    """Print one medication record on a single line."""
    print(
        f"Medication ID: {record.get('medication_id') or ''} | "
        f"Patient ID: {record.get('patient_id') or ''} | "
        f"Name: {record.get('name') or ''} | "
        f"Dosage: {record.get('dosage') or ''} | "
        f"Frequency: {record.get('frequency') or ''} | "
        f"Start date: {record.get('start_date') or ''} | "
        f"End date: {record.get('end_date') or ''}",
        flush=True,
    )


def _valid_dosage(value):
    """Return True for a positive numeric dosage, optionally followed by a unit."""
    match = DOSAGE_PATTERN.fullmatch(value)
    if match is None:
        return False
    try:
        number = float(match.group(1))
    except ValueError:
        return False
    return math.isfinite(number) and number > 0


def _valid_date(value):
    """Return True if value is a real date in YYYY-MM-DD format."""
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _ask(label, current=None, required=False, validator=None, hint=""):
    """Prompt until a value is valid; blank updates keep the existing value."""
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


def _ask_fields(patient_ids, current=None):
    """Prompt for medication fields, optionally using an existing record."""

    def existing(field):
        return None if current is None else (current.get(field) or "")

    return {
        "patient_id": _ask(
            "Patient ID",
            existing("patient_id"),
            required=True,
            validator=lambda value: value in patient_ids,
            hint="Choose an ID from the existing patient records.",
        ),
        "name": _ask("Medication name", existing("name"), required=True),
        "dosage": _ask(
            "Dosage (positive number, optionally with a unit)",
            existing("dosage"),
            required=True,
            validator=_valid_dosage,
            hint="Enter a positive numeric value, such as 10 or 10 mg.",
        ),
        "frequency": _ask("Frequency", existing("frequency"), required=True),
        "start_date": _ask(
            "Start date (YYYY-MM-DD)",
            existing("start_date"),
            required=True,
            validator=_valid_date,
            hint="Use a real date in YYYY-MM-DD format.",
        ),
        "end_date": _ask(
            "End date (YYYY-MM-DD, optional)",
            existing("end_date"),
            validator=_valid_date,
            hint="Use a real date in YYYY-MM-DD format.",
        ),
    }


@_cancellable(default=False)
def add_medication():
    """Prompt for and save a medication linked to an existing patient.

    Dosage is recorded as entered; this function does not recommend or alter it.
    Returns True if the record was saved.
    """
    medications = _load_records(DATASET)
    patients = _load_records("patients")
    if medications is None or patients is None:
        print("Medication not added. No data was changed.", flush=True)
        return False

    patient_ids = {
        (patient.get("patient_id") or "").strip()
        for patient in patients
        if (patient.get("patient_id") or "").strip()
    }
    if not patient_ids:
        print("Medication not added: no existing patients were found.", flush=True)
        return False

    print("\nAdd a medication", flush=True)
    fields = _ask_fields(patient_ids)
    record = {"medication_id": _next_id(medications), **fields}
    medications.append(record)

    if storage.save_records(DATASET, medications):
        print(f"Medication {record['medication_id']} added.", flush=True)
        return True
    print("Medication not saved.", flush=True)
    return False


def view_medications():
    """Print all medication records and return them as a list."""
    medications = _load_records(DATASET)
    if medications is None:
        return []
    if not medications:
        print("No medications found.", flush=True)
        return []
    for medication in medications:
        _print_medication(medication)
    return medications


@_cancellable(default=[])
def search_medication():
    """Search by exact medication or patient ID, or partial name.

    Returns the matching medication records.
    """
    query = _input("Search by medication ID, name, or patient ID: ").strip()
    if not query:
        print("Please enter an ID or a medication name to search for.", flush=True)
        return []

    medications = _load_records(DATASET)
    if medications is None:
        return []

    lowered = query.lower()
    matches = [
        medication
        for medication in medications
        if (medication.get("medication_id") or "").strip() == query
        or (medication.get("patient_id") or "").strip() == query
        or lowered in (medication.get("name") or "").lower()
    ]
    if not matches:
        print("No matching medications found.", flush=True)
    for medication in matches:
        _print_medication(medication)
    return matches


@_cancellable(default=False)
def update_medication():
    """Update an existing medication; blank field answers keep current values.

    Returns True if the updated record was saved.
    """
    medications = _load_records(DATASET)
    if medications is None:
        print("Update cancelled. No data was changed.", flush=True)
        return False

    medication_id = _input("Medication ID to update: ").strip()
    medication = _find_by_id(medications, medication_id)
    if medication is None:
        print(f"No medication with ID '{medication_id}'.", flush=True)
        return False

    patients = _load_records("patients")
    if patients is None:
        print("Update cancelled. Patient records could not be read.", flush=True)
        return False
    patient_ids = {
        (patient.get("patient_id") or "").strip()
        for patient in patients
        if (patient.get("patient_id") or "").strip()
    }

    print("Press Enter to keep the current value.", flush=True)
    medication.update(_ask_fields(patient_ids, current=medication))
    if storage.save_records(DATASET, medications):
        print(f"Medication {medication_id} updated.", flush=True)
        return True
    print("Update not saved.", flush=True)
    return False


@_cancellable(default=False)
def delete_medication():
    """Delete one medication after confirmation; return True if deleted."""
    medications = _load_records(DATASET)
    if medications is None:
        print("Deletion cancelled. No data was changed.", flush=True)
        return False

    medication_id = _input("Medication ID to delete: ").strip()
    medication = _find_by_id(medications, medication_id)
    if medication is None:
        print(f"No medication with ID '{medication_id}'.", flush=True)
        return False

    answer = _input(
        f"Delete {medication.get('name') or 'this medication'} "
        f"(ID {medication_id})? [y/N]: "
    )
    if answer.strip().lower() != "y":
        print("Deletion cancelled.", flush=True)
        return False

    remaining = [record for record in medications if record is not medication]
    if storage.save_records(DATASET, remaining):
        print(f"Medication {medication_id} deleted.", flush=True)
        return True
    print("Deletion not saved.", flush=True)
    return False
