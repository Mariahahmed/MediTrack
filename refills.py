# Refill monitoring: record and review medication supply in data/refills.csv.

import csv
import functools
from datetime import datetime
from decimal import Decimal, InvalidOperation

import storage

DATASET = "refills"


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


def _next_id(refills):
    """Return a numeric refill ID that is not already in use."""
    taken = {(refill.get("refill_id") or "").strip() for refill in refills}
    number = max(
        (int(value) for value in taken if value.isdecimal()),
        default=0,
    ) + 1
    while str(number) in taken:
        number += 1
    return str(number)


def _find_by_id(refills, refill_id):
    """Return the matching refill record, or None."""
    for refill in refills:
        if (refill.get("refill_id") or "").strip() == refill_id:
            return refill
    return None


def _print_refill(refill):
    """Print one refill record on a single line."""
    print(
        f"Refill ID: {refill.get('refill_id') or ''} | "
        f"Patient ID: {refill.get('patient_id') or ''} | "
        f"Medication ID: {refill.get('medication_id') or ''} | "
        f"Quantity remaining: {refill.get('quantity_remaining') or ''} | "
        f"Refill threshold: {refill.get('refill_threshold') or ''} | "
        f"Last refill date: {refill.get('last_refill_date') or ''}",
        flush=True,
    )


def _nonnegative_decimal(value):
    """Return a finite nonnegative Decimal, or None for invalid input."""
   # Zero is valid because a medication supply may be exhausted.
   # Reject negative, nonnumeric, and non-finite quantities.
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not number.is_finite() or number < 0:
        return None
    return number


def _valid_date(value):
    """Return True if value is a real date in YYYY-MM-DD format."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d") == value
    except ValueError:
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


def _medications_for_patient(medications, patient_id):
    """Return medications linked to one patient ID."""
    return [
        medication
        for medication in medications
        if (medication.get("patient_id") or "").strip() == patient_id
    ]


def _ask_medication_id(medications, patient_id, current=None):
    """Prompt for a medication ID belonging to the selected patient."""
    linked_ids = {
        (medication.get("medication_id") or "").strip()
        for medication in _medications_for_patient(medications, patient_id)
        if (medication.get("medication_id") or "").strip()
    }
    if current not in linked_ids:
        current = None
    return _ask(
        "Medication ID",
        current=current,
        required=True,
        validator=lambda value: value in linked_ids,
        hint="Choose a medication ID linked to the selected patient.",
    )


def _load_linked_records():
    """Load refill, patient, and medication records; stop on any read error."""
    refills = _load_records(DATASET)
    patients = _load_records("patients")
    medications = _load_records("medications")
    if refills is None or patients is None or medications is None:
        return None
    return refills, patients, medications


@_cancellable(default=False)
def add_refill():
    """Record remaining supply and its threshold for a patient's medication.

    Quantities are entered explicitly and are not derived from dosage or
    frequency. Returns True if the refill record was saved.
    """
    records = _load_linked_records()
    if records is None:
        print("Refill not added. No data was changed.", flush=True)
        return False
    refills, patients, medications = records

    patient_ids = _patient_ids(patients)
    if not patient_ids:
        print("Refill not added: no existing patients were found.", flush=True)
        return False

    patient_id = _ask(
        "Patient ID",
        required=True,
        validator=lambda value: value in patient_ids,
        hint="Choose an ID from the existing patient records.",
    )
    if not _medications_for_patient(medications, patient_id):
        print(f"Refill not added: patient {patient_id} has no medications.", flush=True)
        return False

    medication_id = _ask_medication_id(medications, patient_id)
    quantity_remaining = _ask(
        "Quantity remaining",
        required=True,
        validator=lambda value: _nonnegative_decimal(value) is not None,
        hint="Enter a finite number greater than or equal to zero.",
    )
    refill_threshold = _ask(
        "Refill threshold",
        required=True,
        validator=lambda value: _nonnegative_decimal(value) is not None,
        hint="Enter a finite number greater than or equal to zero.",
    )
    last_refill_date = _ask(
        "Last refill date (YYYY-MM-DD)",
        required=True,
        validator=_valid_date,
        hint="Use a real date in YYYY-MM-DD format.",
    )

    refill = {
        "refill_id": _next_id(refills),
        "patient_id": patient_id,
        "medication_id": medication_id,
        "quantity_remaining": quantity_remaining,
        "refill_threshold": refill_threshold,
        "last_refill_date": last_refill_date,
    }
    refills.append(refill)

    if storage.save_records(DATASET, refills):
        print(f"Refill record {refill['refill_id']} added.", flush=True)
        return True
    print("Refill record not saved.", flush=True)
    return False


def view_refills():
    """Print all refill records and return them as a list."""
    refills = _load_records(DATASET)
    if refills is None:
        return []
    if not refills:
        print("No refill records found.", flush=True)
        return []
    for refill in refills:
        _print_refill(refill)
    return refills


@_cancellable(default=[])
def search_refill():
    """Search by refill ID, patient ID, medication ID, or medication name."""
    query = _input(
        "Search by refill ID, patient ID, medication ID, or medication name: "
    ).strip()
    if not query:
        print("Please enter an ID or medication name to search for.", flush=True)
        return []

    refills = _load_records(DATASET)
    medications = _load_records("medications")
    if refills is None or medications is None:
        return []

    lowered = query.lower()
    medication_names = {
        (medication.get("medication_id") or "").strip():
            (medication.get("name") or "")
        for medication in medications
    }
    matches = [
        refill
        for refill in refills
        if (refill.get("refill_id") or "").strip() == query
        or (refill.get("patient_id") or "").strip() == query
        or (refill.get("medication_id") or "").strip() == query
        or lowered in medication_names.get(
            (refill.get("medication_id") or "").strip(), ""
        ).lower()
    ]
    if not matches:
        print("No matching refill records found.", flush=True)
    for refill in matches:
        _print_refill(refill)
    return matches


@_cancellable(default=False)
def update_refill():
    """Safely update a refill record while preserving its patient link.

    Blank field answers keep current values. Returns True if saved.
    """
    refills = _load_records(DATASET)
    if refills is None:
        print("Update cancelled. No data was changed.", flush=True)
        return False

    refill_id = _input("Refill ID to update: ").strip()
    refill = _find_by_id(refills, refill_id)
    if refill is None:
        print(f"No refill record with ID '{refill_id}'.", flush=True)
        return False

    patients = _load_records("patients")
    medications = _load_records("medications")
    if patients is None or medications is None:
        print("Update cancelled. Patient or medication records could not be read.", flush=True)
        return False

    patient_ids = _patient_ids(patients)
    current_patient_id = (refill.get("patient_id") or "").strip()
    if current_patient_id not in patient_ids:
        current_patient_id = None
    patient_id = _ask(
        "Patient ID",
        current=current_patient_id,
        required=True,
        validator=lambda value: value in patient_ids,
        hint="Choose an ID from the existing patient records.",
    )
    if not _medications_for_patient(medications, patient_id):
        print(f"Update cancelled: patient {patient_id} has no medications.", flush=True)
        return False

    medication_id = _ask_medication_id(
        medications,
        patient_id,
        current=refill.get("medication_id"),
    )
    quantity_remaining = _ask(
        "Quantity remaining",
        current=refill.get("quantity_remaining") or None,
        required=True,
        validator=lambda value: _nonnegative_decimal(value) is not None,
        hint="Enter a finite number greater than or equal to zero.",
    )
    refill_threshold = _ask(
        "Refill threshold",
        current=refill.get("refill_threshold") or None,
        required=True,
        validator=lambda value: _nonnegative_decimal(value) is not None,
        hint="Enter a finite number greater than or equal to zero.",
    )
    last_refill_date = _ask(
        "Last refill date (YYYY-MM-DD)",
        current=refill.get("last_refill_date") or None,
        required=True,
        validator=_valid_date,
        hint="Use a real date in YYYY-MM-DD format.",
    )
    refill.update({
        "patient_id": patient_id,
        "medication_id": medication_id,
        "quantity_remaining": quantity_remaining,
        "refill_threshold": refill_threshold,
        "last_refill_date": last_refill_date,
    })

    if storage.save_records(DATASET, refills):
        print(f"Refill record {refill_id} updated.", flush=True)
        return True
    print("Update not saved.", flush=True)
    return False


@_cancellable(default=False)
def delete_refill():
    """Delete one refill record after confirmation; return True if deleted."""
    refills = _load_records(DATASET)
    if refills is None:
        print("Deletion cancelled. No data was changed.", flush=True)
        return False

    refill_id = _input("Refill ID to delete: ").strip()
    refill = _find_by_id(refills, refill_id)
    if refill is None:
        print(f"No refill record with ID '{refill_id}'.", flush=True)
        return False

    answer = _input(f"Delete refill record {refill_id}? [y/N]: ")
    if answer.strip().lower() != "y":
        print("Deletion cancelled.", flush=True)
        return False

    remaining = [record for record in refills if record is not refill]
    if storage.save_records(DATASET, remaining):
        print(f"Refill record {refill_id} deleted.", flush=True)
        return True
    print("Deletion not saved.", flush=True)
    return False


def check_low_supply():
    """Print and return low-supply records using each medication's latest entry.

    A record is low when quantity_remaining is less than or equal to its
    refill_threshold. For multiple entries for one patient/medication pair,
    the latest valid last_refill_date is used; equal dates use the last CSV row.
    """
    refills = _load_records(DATASET)
    medications = _load_records("medications")
    if refills is None or medications is None:
        return []

    medication_by_id = {
        (medication.get("medication_id") or "").strip(): medication
        for medication in medications
    }
    latest = {}
    for refill in refills:
        medication_id = (refill.get("medication_id") or "").strip()
        patient_id = (refill.get("patient_id") or "").strip()
        medication = medication_by_id.get(medication_id)
        if (
            medication is None
            or (medication.get("patient_id") or "").strip() != patient_id
        ):
            print(
                f"Skipping refill {refill.get('refill_id') or ''}: "
                "patient and medication do not match.",
                flush=True,
            )
            continue

        date_text = (refill.get("last_refill_date") or "").strip()
        if not _valid_date(date_text):
            print(
                f"Skipping refill {refill.get('refill_id') or ''}: "
                f"invalid last refill date '{date_text}'.",
                flush=True,
            )
            continue

        last_refill_date = datetime.strptime(date_text, "%Y-%m-%d").date()
        key = (patient_id, medication_id)
        if key not in latest or last_refill_date >= latest[key][0]:
            latest[key] = (last_refill_date, refill)

    low_supply = []
    for _, refill in latest.values():
        quantity = _nonnegative_decimal(refill.get("quantity_remaining"))
        threshold = _nonnegative_decimal(refill.get("refill_threshold"))
        if quantity is None or threshold is None:
            print(
                f"Skipping refill {refill.get('refill_id') or ''}: "
                "quantity or threshold is not a valid nonnegative number.",
                flush=True,
            )
            continue
        if quantity <= threshold:
            low_supply.append(refill)
            medication = medication_by_id[
                (refill.get("medication_id") or "").strip()
            ]
            print(
                f"LOW SUPPLY ALERT: Patient {refill.get('patient_id') or ''} | "
                f"Medication {medication.get('name') or refill.get('medication_id') or ''} "
                f"(ID {refill.get('medication_id') or ''}) | "
                f"Remaining: {refill.get('quantity_remaining')} | "
                f"Threshold: {refill.get('refill_threshold')}",
                flush=True,
            )
    if not low_supply:
        print("No medications are at or below their refill thresholds.", flush=True)
    return low_supply
