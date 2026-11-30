# Summary reports for the existing MediTrack CSV datasets.

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation

import storage

DATASETS = ("patients", "medications", "reminders", "refills", "lab_tests")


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


def summarize_patients(patient_records):
    """Return the number of registered patient records with an ID."""
    total = 0
    for patient in patient_records:
        if (patient.get("patient_id") or "").strip():
            total += 1
        else:
            print("Skipping a patient record without a patient ID.", flush=True)
    return {"total": total}


def summarize_medications(medication_records):
    """Return medication total and counts grouped by patient ID."""
    medications_by_patient = {}
    total = 0
    for medication in medication_records:
        if not (medication.get("medication_id") or "").strip():
            print("Skipping a medication record without a medication ID.", flush=True)
            continue
        patient_id = (medication.get("patient_id") or "").strip() or "Unassigned"
        medications_by_patient[patient_id] = (
            medications_by_patient.get(patient_id, 0) + 1
        )
        total += 1
    return {
        "total": total,
        "by_patient": medications_by_patient,
    }


def summarize_pending_reminders(reminder_records):
    """Return pending reminder count and the matching reminder records."""
    pending = []
    for reminder in reminder_records:
        if not (reminder.get("reminder_id") or "").strip():
            print("Skipping a reminder record without a reminder ID.", flush=True)
            continue
        if (reminder.get("status") or "").strip().casefold() == "pending":
            pending.append(reminder)
    return {
        "total": len(pending),
        "records": pending,
    }


def _valid_date(value):
    """Return True if value is a real date in YYYY-MM-DD format."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d") == value
    except ValueError:
        return False


def _nonnegative_decimal(value):
    """Return a finite nonnegative Decimal, or None for invalid input."""
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not number.is_finite() or number < 0:
        return None
    return number


def find_low_supply_refills(refill_records, medication_records):
    """Return latest valid refill records at or below their thresholds.

    The logic matches the refill module: use the latest valid date for each
    patient/medication pair and require the medication to belong to that patient.
    """
    medications_by_id = {
        (medication.get("medication_id") or "").strip(): medication
        for medication in medication_records
        if (medication.get("medication_id") or "").strip()
    }
    latest_by_medication = {}

    for refill in refill_records:
        refill_id = (refill.get("refill_id") or "").strip()
        patient_id = (refill.get("patient_id") or "").strip()
        medication_id = (refill.get("medication_id") or "").strip()
        medication = medications_by_id.get(medication_id)
        if (
            not refill_id
            or medication is None
            or (medication.get("patient_id") or "").strip() != patient_id
        ):
            print(
                f"Skipping refill {refill_id or '(missing ID)'}: "
                "patient and medication do not match.",
                flush=True,
            )
            continue

        date_text = (refill.get("last_refill_date") or "").strip()
        if not _valid_date(date_text):
            print(
                f"Skipping refill {refill_id}: "
                f"invalid last refill date '{date_text}'.",
                flush=True,
            )
            continue

        refill_date = datetime.strptime(date_text, "%Y-%m-%d").date()
        key = (patient_id, medication_id)
        if key not in latest_by_medication or refill_date >= latest_by_medication[key][0]:
            latest_by_medication[key] = (refill_date, refill)

    low_supply = []
    for _, refill in latest_by_medication.values():
        quantity = _nonnegative_decimal(refill.get("quantity_remaining"))
        threshold = _nonnegative_decimal(refill.get("refill_threshold"))
        if quantity is None or threshold is None:
            print(
                f"Skipping refill {refill.get('refill_id')}: "
                "quantity or threshold is not a valid nonnegative number.",
                flush=True,
            )
            continue
        if quantity <= threshold:
            low_supply.append(refill)
    return low_supply


def summarize_lab_tests(lab_test_records):
    """Count scheduled and completed tests using the lab module's statuses."""
    scheduled = 0
    completed = 0
    for test in lab_test_records:
        if not (test.get("test_id") or "").strip():
            print("Skipping a lab test record without a test ID.", flush=True)
            continue
        status = (test.get("status") or "").strip().casefold()
        has_result = bool((test.get("result") or "").strip())
        if status == "scheduled" and not has_result:
            scheduled += 1
        elif status in {"result recorded", "completed"} and has_result:
            completed += 1
    return {
        "scheduled": scheduled,
        "completed": completed,
    }


def build_report():
    """Load all CSV datasets and return a combined report, or None on error."""
   # Collect all five datasets before building the summary.
   # Stop if any dataset cannot be read to avoid a partial report.
    datasets = {}
    for name in DATASETS:
        records = _load_records(name)
        if records is None:
            print(f"Report not generated because {name} data could not be read.", flush=True)
            return None
        datasets[name] = records

    return {
        "patients": summarize_patients(datasets["patients"]),
        "medications": summarize_medications(datasets["medications"]),
        "reminders": summarize_pending_reminders(datasets["reminders"]),
        "low_supply_refills": find_low_supply_refills(
            datasets["refills"],
            datasets["medications"],
        ),
        "lab_tests": summarize_lab_tests(datasets["lab_tests"]),
    }


def print_report(report):
    """Print a combined report and return True, or False for invalid input."""
    if not isinstance(report, dict):
        print("Cannot print report: report data is invalid.", flush=True)
        return False

    try:
        patients = report["patients"]
        medications = report["medications"]
        reminders = report["reminders"]
        low_supply_refills = report["low_supply_refills"]
        lab_tests = report["lab_tests"]
        print("\nMediTrack Summary", flush=True)
        print(f"Registered patients: {patients['total']}", flush=True)
        print(f"Medications: {medications['total']}", flush=True)
        print("Medications by patient:", flush=True)
        if medications["by_patient"]:
            for patient_id, count in sorted(medications["by_patient"].items()):
                print(f"  Patient {patient_id}: {count}", flush=True)
        else:
            print("  None", flush=True)
        print(f"Pending reminders: {reminders['total']}", flush=True)
        print(f"Low-supply refill records: {len(low_supply_refills)}", flush=True)
        print(f"Scheduled lab tests: {lab_tests['scheduled']}", flush=True)
        print(f"Completed lab tests: {lab_tests['completed']}", flush=True)
        return True
    except (AttributeError, KeyError, TypeError) as error:
        print(f"Cannot print report: missing or invalid summary data ({error}).", flush=True)
        return False


def generate_report():
    """Build, print, and return the combined report; return None on read errors."""
    report = build_report()
    if report is None:
        return None
    if not print_report(report):
        return None
    return report
