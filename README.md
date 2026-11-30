About the Project:

MediTrack helps chronic condition patients, hospital pharmacists, and doctors manage medications, track lab tests, appointments, refills, and help avoid delays in obtaining medication, and missing medications.

MediTrack helps three groups of users. Patients can set medication schedules and appointments. Pharmacists and doctors can manage patients and medications.

Development Environment:

GitHub Codespaces for the development environment.

GitHub Copilot for coding.

Python.

Visual Studio Code for the editor.

Git & GitHub for version control.

CSV files for data storage.

Application:

Python console application.

Run in the terminal with: python -u main.py.

Python Concepts Used:

Variables and data types (patient information, dosages, status).

Strings and string methods (for normalizing and correcting).

Conditional statements (if/elif/else).

Loops (for/while).

Lists and dictionaries.

Functions.

Exception handling.

CSV file handling.

Tuples and sets.

Searching.

Regular expressions (regex).

Lambda functions.

Decorators.

Modules and imports.

Project Structure:

main.py - The main entry point, menus, and mapping user actions to commands.

storage.py - Creation, saving, and reading CSV files.

patients.py - Patient records management.

medications.py - Medication management.

reminders.py - Reminders management (medication). It does not send text notifications.

refills.py - Refill management (medication).

lab_tests.py - Laboratory test management. It does not perform diagnosis.

reports.py - Generating reports on patients, medications, and laboratory test data.