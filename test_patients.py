# test_patients.py
# Temporary checks for patients.py. Prints PASS or FAIL for each test.
# Uses a temporary CSV folder, so the real data/patients.csv is never touched.
# Run from the project folder with: python test_patients.py

import csv
import os
import shutil
import tempfile

import storage

results = []


def report(test_id, description, passed, detail=""):
    """Print a PASS or FAIL line for one test and record the outcome."""
    status = "PASS" if passed else "FAIL"
    suffix = f" ({detail})" if detail else ""
    print(f"Test {test_id}: {status} - {description}{suffix}")
    results.append(passed)


def check(test_id, description, func):
    """Run a test function that returns (passed, detail). Catch any exception."""
    try:
        passed, detail = func()
    except Exception as error:
        passed, detail = False, f"raised {error!r}"
    report(test_id, description, passed, detail)


# Test 1: patients.py imports successfully.
try:
    import patients
    import_error = None
except Exception as error:
    patients = None
    import_error = error

report(1, "patients.py imports successfully",
       import_error is None,
       f"raised {import_error!r}" if import_error else "imported")


# Test 2: all five public functions exist and are callable.
def test_public_functions():
    names = ["add_patient", "view_patients", "search_patient",
             "update_patient", "delete_patient"]
    missing = [n for n in names if not callable(getattr(patients, n, None))]
    return not missing, f"missing: {', '.join(missing)}" if missing else "all present"


check(2, "all five public functions exist", test_public_functions)


# Test 3: _next_id() returns unique numeric IDs.
def test_next_id():
    # Gaps and a non-ASCII digit ("²") must not break the numbering.
    existing = [{"patient_id": "1"}, {"patient_id": "3"}, {"patient_id": "²"}]
    new_id = patients._next_id(existing)
    ok_gap = new_id == "4" and new_id.isdecimal()

    # Empty list starts at 1.
    ok_empty = patients._next_id([]) == "1"

    # Repeated appends must never produce a duplicate ID.
    records = []
    for _ in range(20):
        records.append({"patient_id": patients._next_id(records)})
    ids = [r["patient_id"] for r in records]
    ok_unique = len(set(ids)) == len(ids) and all(i.isdecimal() for i in ids)

    passed = ok_gap and ok_empty and ok_unique
    return passed, f"gap={new_id!r}, empty_ok={ok_empty}, unique_ok={ok_unique}"


check(3, "_next_id() generates unique numeric IDs", test_next_id)


# Test 4: _valid_date() accepts real YYYY-MM-DD dates and rejects others.
def test_valid_date():
    accepted = ["1985-03-21", "2000-02-29"]
    rejected = ["", "not a date", "1985-02-30", "1985-13-01", "21/03/1985"]
    bad_accept = [d for d in accepted if not patients._valid_date(d)]
    bad_reject = [d for d in rejected if patients._valid_date(d)]
    passed = not bad_accept and not bad_reject
    detail = f"wrongly rejected={bad_accept}, wrongly accepted={bad_reject}"
    return passed, detail


check(4, "_valid_date() accepts valid and rejects invalid dates", test_valid_date)


# Test 5: _valid_phone() accepts valid phone numbers and rejects invalid ones.
def test_valid_phone():
    accepted = ["+1 (555) 123-4567", "555-1234", "020 7946 0958"]
    rejected = ["", "abc", "12", "555-CALL-NOW", "+"]
    bad_accept = [p for p in accepted if not patients._valid_phone(p)]
    bad_reject = [p for p in rejected if patients._valid_phone(p)]
    passed = not bad_accept and not bad_reject
    detail = f"wrongly rejected={bad_accept}, wrongly accepted={bad_reject}"
    return passed, detail


check(5, "_valid_phone() accepts valid and rejects invalid phone numbers",
      test_valid_phone)


# Tests 6 and 7 need a patients.csv. Use a temporary folder and point
# storage.get_file_path at it, so the real data/ folder is never touched.
tmpdir = tempfile.mkdtemp(prefix="meditrack_test_")
temp_csv = os.path.join(tmpdir, "patients.csv")
original_get_file_path = storage.get_file_path


def use_temp_csv(text):
    """Write text to the temp CSV and route storage.get_file_path to it."""
    with open(temp_csv, "w", newline="", encoding="utf-8") as file:
        file.write(text)

    def fake_get_file_path(name):
        if name == "patients":
            return temp_csv
        return original_get_file_path(name)

    storage.get_file_path = fake_get_file_path


VALID_HEADER = ",".join(storage.SCHEMAS["patients"]["headers"])

try:
    # Test 6: a valid CSV returns a list of dicts with the schema keys.
    def test_load_valid():
        use_temp_csv(
            VALID_HEADER + "\n"
            "1,Ann Lee,1985-03-21,555-123-4567,1 Main St\n"
        )
        rows = patients._load_patients()
        if not isinstance(rows, list):
            return False, f"returned {rows!r}"
        ok_name = len(rows) == 1 and rows[0]["name"] == "Ann Lee"
        ok_keys = rows and set(rows[0]) == set(storage.SCHEMAS["patients"]["headers"])
        return bool(ok_name and ok_keys), f"{len(rows)} row(s)"

    check(6, "_load_patients() returns a list for a valid CSV", test_load_valid)

    # Test 7: a CSV with a wrong header returns None.
    def test_load_bad_header():
        use_temp_csv(
            "id,full_name,birth,tel,street\n"
            "1,Ann Lee,1985-03-21,555-123-4567,1 Main St\n"
        )
        rows = patients._load_patients()
        return rows is None, f"returned {rows!r}"

    check(7, "_load_patients() returns None for an invalid header", test_load_bad_header)

finally:
    # Always restore the real function and remove the temp folder.
    storage.get_file_path = original_get_file_path
    shutil.rmtree(tmpdir, ignore_errors=True)


passed_count = sum(results)
print(f"\n{passed_count}/{len(results)} tests passed.")