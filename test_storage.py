# test_storage.py
# Temporary runtime checks for storage.py. Prints PASS or FAIL for each test.
# Run from the project folder with: python test_storage.py

import os

import storage

results = []


def report(test_id, description, passed, detail=""):
    """Print a PASS or FAIL line for one test and record the outcome."""
    status = "PASS" if passed else "FAIL"
    suffix = f" ({detail})" if detail else ""
    print(f"Test {test_id}: {status} - {description}{suffix}")
    results.append(passed)


# Test 1: initialize_storage() should succeed.
try:
    init_ok = storage.initialize_storage()
    report(1, "initialize_storage() returns True", init_ok is True,
           f"returned {init_ok!r}")
except Exception as error:
    report(1, "initialize_storage() returns True", False, f"raised {error!r}")

# Test 2: all five CSV files should exist in data/.
missing = [
    name for name in storage.SCHEMAS
    if not os.path.exists(storage.get_file_path(name))
]
report(2, "all five CSV files exist", not missing,
       f"missing: {', '.join(missing)}" if missing else "all present")

# Test 3: reading patients should return a list of dictionaries.
try:
    patients = storage.read_records("patients")
    print("Patients data:", patients)
    is_list_of_dicts = isinstance(patients, list) and all(
        isinstance(row, dict) for row in patients
    )
    report(3, 'read_records("patients") returns a list of dicts',
           is_list_of_dicts, f"{len(patients)} row(s)")
except Exception as error:
    report(3, 'read_records("patients") returns a list of dicts', False,
           f"raised {error!r}")

# Test 4: an unknown data set name should return an empty list.
try:
    unknown = storage.read_records("unknown_set")
    report(4, 'read_records("unknown_set") returns []', unknown == [],
           f"returned {unknown!r}")
except Exception as error:
    report(4, 'read_records("unknown_set") returns []', False,
           f"raised {error!r}")

# Summary.
passed_count = sum(results)
print(f"\n{passed_count}/{len(results)} tests passed.")