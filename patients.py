# patients.py
# Patient management: add, view, search, update, and delete patient records
# stored in data/patients.csv.

import csv
import functools
import re
from datetime import datetime

import storage

DATASET = "patients"
HEADERS = storage.SCHEMAS[DATASET]["headers"]

# Digits, spaces, parentheses, dashes, and an optional leading "+", 7 to 20 characters.
PHONE_PATTERN = re.compile(r"^\+?[0-9 ()\-]{7,20}$")


class _Cancelled(Exception):
    """Raised when the user presses Ctrl+C or input ends. Nothing is saved."""


def _input(prompt):
    """Call input(), turning Ctrl+C or end-of-input into _Cancelled."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        raise _Cancelled() from None


def _cancellable(default):
    """Decorator: if the user cancels during input, print a message and return default."""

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


def _load_patients():
    """Return all patients from patients.csv, or None if it cannot be read safely.

    The whole file is read here, not through storage.read_records(), which
    returns [] on errors. An empty list would then be saved over real data.
    Any read, decode, or parse error returns None, and the caller stops.
    """
    path = storage.get_file_path(DATASET)
    try:
        with open(path, "r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != HEADERS:
                print("Cannot read patient data: patients.csv has an unexpected header.", flush=True)
                return None
            # Keep only the schema columns, and turn missing values into "".
            return [
                {header: (row.get(header) or "") for header in HEADERS}
                for row in reader
            ]
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        print(f"Cannot read patient data: {error}", flush=True)
        return None


def _next_id(patients):
    """Return a numeric patient ID that is not already in use."""
    taken = {(p.get("patient_id") or "").strip() for p in patients}
    number = max((int(i) for i in taken if i.isdecimal()), default=0) + 1
    while str(number) in taken:
        number += 1
    return str(number)


def _find_by_id(patients, patient_id):
    """Return the first patient with the given ID, or None."""
    for patient in patients:
        if (patient.get("patient_id") or "").strip() == patient_id:
            return patient
    return None


def _print_patient(patient):
    """Print one patient record on a single line."""
    print(
        f"ID: {patient.get('patient_id') or ''} | "
        f"Name: {patient.get('name') or ''} | "
        f"DOB: {patient.get('date_of_birth') or ''} | "
        f"Phone: {patient.get('phone') or ''} | "
        f"Address: {patient.get('address') or ''}",
        flush=True,
    )


def _valid_date(text):
    """Return True if text is a real date in YYYY-MM-DD format."""
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def _valid_phone(text):
    """Return True if text looks like a phone number."""
    return bool(PHONE_PATTERN.match(text))


def _ask(label, current=None, required=False, validator=None, hint=""):
    """Prompt until the answer is valid.

    When current is given (update), a blank answer keeps current.
    Otherwise a blank answer is rejected if required, or returned as "".
    """
    prompt = label
    if current is not None:
        prompt += f" [{current}]"
    prompt += ": "

    while True:
        answer = _input(prompt).strip()
        if not answer:
            # Keep an existing non-empty value. A required field that is empty
            # must be filled in, even during an update.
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


def _ask_fields(current=None):
    """Prompt for the patient fields. Pass an existing record to edit it."""

    def existing(field):
        return None if current is None else (current.get(field) or "")

    return {
        "name": _ask("Name", existing("name"), required=True),
        "date_of_birth": _ask(
            "Date of birth (YYYY-MM-DD)", existing("date_of_birth"),
            required=True, validator=_valid_date,
            hint="Use the format YYYY-MM-DD, for example 1985-03-21.",
        ),
        "phone": _ask(
            "Phone", existing("phone"), validator=_valid_phone,
            hint="Use digits, spaces, parentheses, dashes, or a leading +.",
        ),
        "address": _ask("Address", existing("address")),
    }


@_cancellable(default=False)
def add_patient():
    """Ask for a new patient's details and append them to patients.csv.

    Returns True if the patient was saved.
    """
    patients = _load_patients()
    if patients is None:
        print("Patient not added. No data was changed.", flush=True)
        return False

    print("\nAdd a new patient", flush=True)
    fields = _ask_fields()
    record = {"patient_id": _next_id(patients), **fields}
    patients.append(record)

    if storage.save_records(DATASET, patients):
        print(f"Patient {record['patient_id']} added.", flush=True)
        return True
    print("Patient not saved.", flush=True)
    return False


def view_patients():
    """Print every patient. Returns the list of patients."""
    patients = _load_patients()
    if patients is None:
        return []
    if not patients:
        print("No patients found.", flush=True)
        return []
    for patient in patients:
        _print_patient(patient)
    return patients


@_cancellable(default=[])
def search_patient():
    """Find patients by exact ID or by part of the name, ignoring case.

    Returns the list of matching patients.
    """
    query = _input("Search by patient ID or name: ").strip()
    if not query:
        print("Please enter an ID or a name to search for.", flush=True)
        return []

    patients = _load_patients()
    if patients is None:
        return []

    lowered = query.lower()
    matches = [
        p for p in patients
        if (p.get("patient_id") or "").strip() == query
        or lowered in (p.get("name") or "").lower()
    ]
    if not matches:
        print("No matching patients found.", flush=True)
    for patient in matches:
        _print_patient(patient)
    return matches


@_cancellable(default=False)
def update_patient():
    """Change one patient's details. Blank answers keep the current values.

    Returns True if the patient was saved.
    """
    patients = _load_patients()
    if patients is None:
        print("Update cancelled. No data was changed.", flush=True)
        return False

    patient_id = _input("Patient ID to update: ").strip()
    patient = _find_by_id(patients, patient_id)
    if patient is None:
        print(f"No patient with ID '{patient_id}'.", flush=True)
        return False

    print("Press Enter to keep the current value.", flush=True)
    patient.update(_ask_fields(current=patient))

    if storage.save_records(DATASET, patients):
        print(f"Patient {patient_id} updated.", flush=True)
        return True
    print("Update not saved.", flush=True)
    return False


@_cancellable(default=False)
def delete_patient():
    """Delete one patient after confirmation. Returns True if deleted."""
    patients = _load_patients()
    if patients is None:
        print("Deletion cancelled. No data was changed.", flush=True)
        return False

    patient_id = _input("Patient ID to delete: ").strip()
    patient = _find_by_id(patients, patient_id)
    if patient is None:
        print(f"No patient with ID '{patient_id}'.", flush=True)
        return False

    answer = _input(f"Delete {patient.get('name') or 'this patient'} (ID {patient_id})? [y/N]: ")
    if answer.strip().lower() != "y":
        print("Deletion cancelled.", flush=True)
        return False

    # Compare by identity so only the selected row is removed.
    remaining = [p for p in patients if p is not patient]
    if storage.save_records(DATASET, remaining):
        print(f"Patient {patient_id} deleted.", flush=True)
        return True
    print("Deletion not saved.", flush=True)
    return False