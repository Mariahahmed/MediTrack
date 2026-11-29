# storage.py
# CSV storage: read and write MediTrack data files in the data/ folder.
#
# Each data set (patients, medications, reminders, refills, lab_tests) is
# stored as one CSV file in the data/ folder. Functions here take a data set
# name rather than a file path, so callers cannot read or write outside data/.

import csv
import os

# Absolute path to the data/ folder next to this file.
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# Maps each data set name to its CSV file name and column headers.
# The headers define the column order used when saving.
SCHEMAS = {
    "patients": {
        "file": "patients.csv",
        "headers": ["patient_id", "name", "date_of_birth", "phone", "address"],
    },
    "medications": {
        "file": "medications.csv",
        "headers": [
            "medication_id", "patient_id", "name", "dosage",
            "frequency", "start_date", "end_date",
        ],
    },
    "reminders": {
        "file": "reminders.csv",
        "headers": [
            "reminder_id", "patient_id", "medication_id",
            "reminder_time", "status",
        ],
    },
    "refills": {
        "file": "refills.csv",
        "headers": [
            "refill_id", "patient_id", "medication_id",
            "quantity_remaining", "refill_threshold", "last_refill_date",
        ],
    },
    "lab_tests": {
        "file": "lab_tests.csv",
        "headers": [
            "test_id", "patient_id", "test_name",
            "scheduled_date", "result", "status",
        ],
    },
}


def _is_valid_name(name):
    """Return True if name is a known data set. Print an error otherwise."""
    if name not in SCHEMAS:
        print(f"Unknown data set: '{name}'.", flush=True)
        return False
    return True


def get_file_path(name):
    """Return the full path of the CSV file for a data set name.

    Raises KeyError if the name is not in SCHEMAS.
    """
    return os.path.join(DATA_DIR, SCHEMAS[name]["file"])


def initialize_storage():
    """Create the data/ folder and any missing CSV files with headers.

    Existing non-empty CSV files are left untouched. Missing or empty files
    are initialized with their schema headers. Returns True if every file is
    ready, False if any step failed.
    """
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except OSError as error:
        print(f"Could not create data folder: {error}", flush=True)
        return False

    success = True
    for name, schema in SCHEMAS.items():
        path = get_file_path(name)
        try:
            # Preserve existing data; initialize only missing or empty files.
            if os.path.exists(path) and os.path.getsize(path) > 0:
                continue
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=schema["headers"])
                writer.writeheader()
        except OSError as error:
            print(f"Could not create {path}: {error}", flush=True)
            success = False

    return success


def read_records(name):
    """Read all rows of a data set and return them as a list of dictionaries.

    Each dictionary maps a header name to its value for that row. Returns an
    empty list if the name is unknown, the file is missing, or it cannot be
    read.
    """
    if not _is_valid_name(name):
        return []

    path = get_file_path(name)
    try:
        with open(path, "r", newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))
    except FileNotFoundError:
        print(f"File not found: {path}. Run initialize_storage() first.", flush=True)
        return []
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        print(f"Could not read {path}: {error}", flush=True)
        return []


def save_records(name, records):
    """Overwrite a data set's CSV file with the given list of dictionaries.

    Each dictionary should use the keys listed in the data set's headers.
    The header row is written first, followed by one row per record.
    Returns True on success, False otherwise.
    """
    if not _is_valid_name(name):
        return False

    path = get_file_path(name)
    headers = SCHEMAS[name]["headers"]
    try:
        with open(path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=headers)
            writer.writeheader()
            writer.writerows(records)
        return True
    except (OSError, csv.Error, ValueError) as error:
        print(f"Could not save {path}: {error}", flush=True)
        return False