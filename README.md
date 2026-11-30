# MediTrack

## About the Project

MediTrack is a healthcare application that supports people with chronic
conditions, hospital pharmacists, and doctors. Patients can use it at home to
keep track of medication schedules and appointments. It aims to help address
missed doses, delays in obtaining prescribed medications, missed laboratory
tests, and difficulties tracking medication refills and remaining supplies.

The application is intended for three groups: patients with chronic
conditions, pharmacists, and doctors. Its features include patient and
medication management, medication schedule and quantity tracking, laboratory
test registration and scheduling, notifications and reminders for patients
and pharmacists, and data reports.

## Development Environment

- GitHub Codespaces — development environment.
- GitHub Copilot — coding assistant.
- Python — programming language.
- Visual Studio Code (VS Code) — code editor.
- Git & GitHub — version control and collaboration.
- CSV files — application data storage.

## Application

- Type: Python console application
- Run from the terminal:

  ```bash
  python -u main.py
  ```

## Python Concepts Used

1. Variables and data types — Store patient information, medication
   dosages, and reminder statuses.
2. Strings and string methods — Normalize and correct text.
3. Conditional statements (`if` / `elif` / `else`) — Make decisions, such
   as determining medication quantities or test schedules.
4. Loops (`for` / `while`) — Iterate through patient and medication
   records and keep the main menu open until the user exits.
5. Lists and dictionaries — Group patient and medication records.
6. Functions — Add, delete, update, and view records; validate input; and
   save data.
7. Exception handling (`try` / `except`) — Handle unexpected errors and
   help prevent the application from stopping unexpectedly.
8. CSV file handling — Read and save patient, medication, and dosage
   records.
9. Tuples and sets — Store collections of values and unique identifiers.
10. Searching — Find a patient by their unique ID or name.
11. Regular expressions (regex) — Validate dosage formats.
12. Lambda functions — Check that a patient ID matches.
13. Decorators — Handle cancelled input.
14. Modules and imports — Import modules such as `csv`, `math`, `re`, and
    `storage`.

## Project Structure

- `main.py` — Starts the application, displays menus, and connects menu
  choices to their actions.
- `storage.py` — Creates CSV files and reads and saves data.
- `patients.py` — Manages patient records.
- `medications.py` — Manages medications.
- `reminders.py` — Manages medication reminders; it does not send phone
  notifications.
- `refills.py` — Manages medication refill records.
- `lab_tests.py` — Schedules laboratory tests; it does not diagnose medical
  conditions.
- `reports.py` — Generates reports and summaries of patient, medication, and
  laboratory test data.
