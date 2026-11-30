# Medication reminders stored in data/reminders.csv.

import csv
import functools
from datetime import datetime

import storage

DATASET = "reminders"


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


def _next_id(reminders):
    """Return a numeric reminder ID that is not already in use."""
    taken = {(reminder.get("reminder_id") or "").strip() for reminder in reminders}
    number = max(
        (int(value) for value in taken if value.isdecimal()),
        default=0,
    ) + 1
    while str(number) in taken:
        number += 1
    return str(number)


def _find_by_id(reminders, reminder_id):
    """Return the matching reminder, or None."""
    for reminder in reminders:
        if (reminder.get("reminder_id") or "").strip() == reminder_id:
            return reminder
    return None


def _print_reminder(reminder):
    """Print one reminder record on a single line."""
    print(
        f"Reminder ID: {reminder.get('reminder_id') or ''} | "
        f"Patient ID: {reminder.get('patient_id') or ''} | "
        f"Medication ID: {reminder.get('medication_id') or ''} | "
        f"Time: {reminder.get('reminder_time') or ''} | "
        f"Status: {reminder.get('status') or ''}",
        flush=True,
    )


def _valid_time(value):
    """Return True for a valid 24-hour time formatted as HH:MM."""
    try:
        parsed = datetime.strptime(value, "%H:%M")
        return parsed.strftime("%H:%M") == value
    except ValueError:
        return False


def _current_datetime():
    """Return the system's current local date and time."""
    return datetime.now()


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
    """Load reminders, patients, and medications, stopping on any read error."""
    reminders = _load_records(DATASET)
    patients = _load_records("patients")
    medications = _load_records("medications")
    if reminders is None or patients is None or medications is None:
        return None
    return reminders, patients, medications


@_cancellable(default=False)
def add_reminder():
    """Create a pending reminder for a medication belonging to a patient.

    Returns True if the reminder was saved.
    """
    records = _load_linked_records()
    if records is None:
        print("Reminder not added. No data was changed.", flush=True)
        return False
    reminders, patients, medications = records

    patient_ids = _patient_ids(patients)
    if not patient_ids:
        print("Reminder not added: no existing patients were found.", flush=True)
        return False

    patient_id = _ask(
        "Patient ID",
        required=True,
        validator=lambda value: value in patient_ids,
        hint="Choose an ID from the existing patient records.",
    )
    if not _medications_for_patient(medications, patient_id):
        print(f"Reminder not added: patient {patient_id} has no medications.", flush=True)
        return False

    medication_id = _ask_medication_id(medications, patient_id)
    reminder_time = _ask(
        "Reminder time (HH:MM)",
        required=True,
        validator=_valid_time,
        hint="Use 24-hour time, such as 08:30 or 17:45.",
    )
    reminder = {
        "reminder_id": _next_id(reminders),
        "patient_id": patient_id,
        "medication_id": medication_id,
        "reminder_time": reminder_time,
        "status": "Pending",
    }
    reminders.append(reminder)

    if storage.save_records(DATASET, reminders):
        print(f"Reminder {reminder['reminder_id']} added.", flush=True)
        return True
    print("Reminder not saved.", flush=True)
    return False


def view_reminders():
    """Print all reminder records and return them as a list."""
    reminders = _load_records(DATASET)
    if reminders is None:
        return []
    if not reminders:
        print("No reminders found.", flush=True)
        return []
    for reminder in reminders:
        _print_reminder(reminder)
    return reminders


@_cancellable(default=[])
def search_reminder():
    """Search reminders by ID, patient ID, medication ID, or medication name."""
    query = _input(
        "Search by reminder ID, patient ID, medication ID, or medication name: "
    ).strip()
    if not query:
        print("Please enter an ID or medication name to search for.", flush=True)
        return []

    reminders = _load_records(DATASET)
    medications = _load_records("medications")
    if reminders is None or medications is None:
        return []

    lowered = query.lower()
    medication_names = {
        (medication.get("medication_id") or "").strip():
            (medication.get("name") or "")
        for medication in medications
    }
    matches = [
        reminder
        for reminder in reminders
        if (reminder.get("reminder_id") or "").strip() == query
        or (reminder.get("patient_id") or "").strip() == query
        or (reminder.get("medication_id") or "").strip() == query
        or lowered in medication_names.get(
            (reminder.get("medication_id") or "").strip(), ""
        ).lower()
    ]
    if not matches:
        print("No matching reminders found.", flush=True)
    for reminder in matches:
        _print_reminder(reminder)
    return matches


@_cancellable(default=False)
def update_reminder():
    """Safely update a reminder while keeping its patient/medication link valid.

    Blank field answers keep current values. Returns True if saved.
    """
    reminders = _load_records(DATASET)
    if reminders is None:
        print("Update cancelled. No data was changed.", flush=True)
        return False

    reminder_id = _input("Reminder ID to update: ").strip()
    reminder = _find_by_id(reminders, reminder_id)
    if reminder is None:
        print(f"No reminder with ID '{reminder_id}'.", flush=True)
        return False

    patients = _load_records("patients")
    medications = _load_records("medications")
    if patients is None or medications is None:
        print("Update cancelled. Patient or medication records could not be read.", flush=True)
        return False

    patient_ids = _patient_ids(patients)
    patient_id = _ask(
        "Patient ID",
        current=reminder.get("patient_id") or None,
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
        current=reminder.get("medication_id"),
    )
    reminder_time = _ask(
        "Reminder time (HH:MM)",
        current=reminder.get("reminder_time") or None,
        required=True,
        validator=_valid_time,
        hint="Use 24-hour time, such as 08:30 or 17:45.",
    )
    status = _ask(
        "Status",
        current=reminder.get("status") or None,
        required=True,
    )
    reminder.update({
        "patient_id": patient_id,
        "medication_id": medication_id,
        "reminder_time": reminder_time,
        "status": status,
    })

    if storage.save_records(DATASET, reminders):
        print(f"Reminder {reminder_id} updated.", flush=True)
        return True
    print("Update not saved.", flush=True)
    return False


@_cancellable(default=False)
def delete_reminder():
    """Delete one reminder after confirmation; return True if deleted."""
    reminders = _load_records(DATASET)
    if reminders is None:
        print("Deletion cancelled. No data was changed.", flush=True)
        return False

    reminder_id = _input("Reminder ID to delete: ").strip()
    reminder = _find_by_id(reminders, reminder_id)
    if reminder is None:
        print(f"No reminder with ID '{reminder_id}'.", flush=True)
        return False

    answer = _input(f"Delete reminder {reminder_id}? [y/N]: ")
    if answer.strip().lower() != "y":
        print("Deletion cancelled.", flush=True)
        return False

    remaining = [record for record in reminders if record is not reminder]
    if storage.save_records(DATASET, remaining):
        print(f"Reminder {reminder_id} deleted.", flush=True)
        return True
    print("Deletion not saved.", flush=True)
    return False


def check_due_reminders(now=None):
    """Print and return reminders scheduled by the current local time today.

    The CSV schema stores a time but no date, so reminder times are treated as
    daily recurring times. A datetime can be passed as `now` for deterministic
    checks; without it, the system's local date and time are used.
    """
    if now is None:
        now = _current_datetime()
    if not isinstance(now, datetime) or (
        now.tzinfo is not None and now.utcoffset() is not None
    ):
        print("Cannot check reminders: expected a local, timezone-naive datetime.", flush=True)
        return []

    reminders = _load_records(DATASET)
    if reminders is None:
        return []
    # Include only pending reminders that are due today.
    # Future reminder times are excluded from the results.
    # This check does not change the stored reminder status.
    due_reminders = []
    for reminder in reminders:
        if (reminder.get("status") or "").strip().casefold() != "pending":
            continue
        value = (reminder.get("reminder_time") or "").strip()
        if not _valid_time(value):
            print(
                f"Skipping reminder {reminder.get('reminder_id') or ''}: "
                f"invalid reminder time '{value}'.",
                flush=True,
            )
            continue
        reminder_time = datetime.strptime(value, "%H:%M").time()
        due_at = datetime.combine(now.date(), reminder_time)
        if due_at <= now:
            due_reminders.append(reminder)

    if not due_reminders:
        print("No reminders are due.", flush=True)
    for reminder in due_reminders:
        _print_reminder(reminder)
    return due_reminders
