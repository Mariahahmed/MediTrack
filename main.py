# Text-based entry point for the MediTrack console application.

import unicodedata

import lab_tests
import medications
import patients
import refills
import reminders
import reports
import storage


SECTIONS = (
    (
        "1",
        "Patient Management",
        patients,
        (
            ("Add patient", "add_patient"),
            ("View patients", "view_patients"),
            ("Search patients", "search_patient"),
            ("Update patient", "update_patient"),
            ("Delete patient", "delete_patient"),
        ),
    ),
    (
        "2",
        "Medication Management",
        medications,
        (
            ("Add medication", "add_medication"),
            ("View medications", "view_medications"),
            ("Search medications", "search_medication"),
            ("Update medication", "update_medication"),
            ("Delete medication", "delete_medication"),
        ),
    ),
    (
        "3",
        "Medication Reminders",
        reminders,
        (
            ("Add reminder", "add_reminder"),
            ("View reminders", "view_reminders"),
            ("Search reminders", "search_reminder"),
            ("Update reminder", "update_reminder"),
            ("Delete reminder", "delete_reminder"),
            ("Check due reminders", "check_due_reminders"),
        ),
    ),
    (
        "4",
        "Refill and Low-Supply Management",
        refills,
        (
            ("Add refill record", "add_refill"),
            ("View refill records", "view_refills"),
            ("Search refill records", "search_refill"),
            ("Update refill record", "update_refill"),
            ("Delete refill record", "delete_refill"),
            ("Check low supply", "check_low_supply"),
        ),
    ),
    (
        "5",
        "Lab Test Management",
        lab_tests,
        (
            ("Schedule lab test", "add_lab_test"),
            ("View lab tests", "view_lab_tests"),
            ("Search lab tests", "search_lab_test"),
            ("Update scheduled lab test", "update_lab_test"),
            ("Delete lab test", "delete_lab_test"),
            ("Record lab result", "record_lab_result"),
            ("Check review alerts (unavailable: schema limitation)", "check_review_alerts"),
        ),
    ),
    (
        "6",
        "Reports",
        reports,
        (
            ("Generate summary report", "generate_report"),
        ),
    ),
)


def _read_choice(prompt):
    """Read a console choice, returning None when input is interrupted."""
    try:
        choice = input(prompt).strip()
        return "".join(
            str(unicodedata.digit(character))
            if character.isdecimal()
            else character
            for character in choice
        )
    except (EOFError, KeyboardInterrupt):
        print("\nInput interrupted.", flush=True)
        return None


def _run_section(title, module, actions):
    """Display a section menu and dispatch choices to its module functions."""
    while True:
        print(f"\n--- {title} ---", flush=True)
        for number, (label, _) in enumerate(actions, start=1):
            print(f"{number}. {label}", flush=True)
        print("0. Back to main menu", flush=True)

        choice = _read_choice("Select an option: ")
        if choice is None:
            return False
        if choice == "0":
            return True

        try:
            action_index = int(choice) - 1
        except ValueError:
            action_index = -1
        if not 0 <= action_index < len(actions):
            print("Invalid selection. Choose one of the listed options.", flush=True)
            continue

        _, function_name = actions[action_index]
        action = getattr(module, function_name, None)
        if not callable(action):
            print(f"Action unavailable: {function_name}.", flush=True)
            continue
        action()


def main():
    """Initialize storage and run the MediTrack console menus."""
    print("Welcome to MediTrack - Chronic Medication Management", flush=True)
    if not storage.initialize_storage():
        print("Storage could not be initialized. MediTrack will close.", flush=True)
        return False

    while True:
        print("\n=== MediTrack Main Menu ===", flush=True)
        for number, title, _, _ in SECTIONS:
            print(f"{number}. {title}", flush=True)
        print("0. Exit", flush=True)

        choice = _read_choice("Select a section: ")
        if choice is None or choice == "0":
            print("Goodbye.", flush=True)
            return True

        section = next(
            (entry for entry in SECTIONS if entry[0] == choice),
            None,
        )
        if section is None:
            print("Invalid selection. Choose one of the listed sections.", flush=True)
            continue

        _, title, module, actions = section
        if not _run_section(title, module, actions):
            print("Goodbye.", flush=True)
            return True


if __name__ == "__main__":
    main()
