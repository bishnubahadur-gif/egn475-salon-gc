
# Nexa Salon

EGN 475 - Software Prototyping

Student: Bishnu Bahadur GC

Instructor: Prof. Gabriel Cespedes

## Project Description
Nexa Salon is a salon appointment booking prototype designed to make booking haircuts, coloring, and styling services easier.

## Technologies
- Python 3.12
- Flask 3.1.3
- Visual Studio Code
- Git and GitHub

## Current Features
- Home page (/)
- About page (/about)

## How to Run
1. Create and activate a Python virtual environment.
2. Install dependencies using:
   pip install -r requirements.txt
3. Start the application using:
   flask --app app run --debug
4. Open http://127.0.0.1:5000

## Project Status
Week 1: Initial Flask setup completed.
## Week 1 Assignment 1.2 – Project Planning

### Project Choice
Option B: Salon Appointment Booking (Nexa Salon, based on Bella Vista Salon).

I chose the salon booking project because appointment scheduling is a common challenge for small businesses. A simple online booking system can help clients save time and help salon staff organize appointments more efficiently.

### Problem Statement
Nexa Salon currently handles appointment requests through phone calls and staff communication. This can cause delays and confusion for clients who want to book services and for staff who manage the schedule. Our prototype will allow clients to view services, choose an available stylist and appointment time, and request bookings, while staff can manage appointment statuses, so that booking becomes faster, clearer, and more organized.

### Target Users

**Persona 1: Maya Sharma – Salon Client**
- Role: Returning salon client
- Main goals: Find available appointments quickly, compare services and prices, and book a preferred stylist.
- Frustrations: Waiting for staff responses and uncertainty about appointment availability.
- Technology comfort: High; regularly uses websites and smartphone apps.
- Quote: "I want to book my haircut when I have time, without waiting for someone to answer the phone."

**Persona 2: Daniel Lopez – Salon Receptionist**
- Role: Receptionist responsible for scheduling appointments
- Main goals: Keep bookings organized, avoid overlapping appointments, and update appointment statuses.
- Frustrations: Repeated phone calls, scheduling conflicts, and last-minute changes.
- Technology comfort: Moderate; comfortable with basic scheduling software.
- Quote: "I need one clear schedule so I can help clients without double-booking anyone."

### Must-Have Features
1. View salon services, prices, and estimated durations.
2. Select a service and available stylist.
3. Choose an available appointment date and time.
4. Enter client name and contact details.
5. Review and submit an appointment request.
6. View appointments and request cancellation or rescheduling.
7. Staff calendar to confirm, complete, or cancel appointments.
8. Staff service management to add or update service details.

### Not in This Prototype
1. Online payments or deposits.
2. SMS or email reminder automation.
3. Native Android or iOS mobile applications.
4. Loyalty points and rewards.
5. Advanced payroll and employee management.

### Project Status
Week 1 Assignment 1.2: Project choice, personas, problem statement, and prototype scope documented.
## Week 3 Assignment 3.1 - Flask Prototype

The Nexa Salon prototype now uses Flask routes, Jinja templates,
a shared layout, and Python sample data.

### How to Run

Activate the virtual environment and install the dependencies:

```powershell
python -m pip install -r requirements.txt
python -m flask --app app run --debug
```

Open http://127.0.0.1:5000 in a web browser.

### Implemented Routes

| Screen | Route |
| --- | --- |
| Home | / |
| Register | /register |
| Log in / log out | /login, /logout |
| Services | /services |
| Service Details | /services/1 |
| Book Appointment | /book |
| Staff Calendar | /calendar |
| My Appointments | /appointments |

### Error Handling

Visiting /services/999 returns a custom 404 error page
with a link back to the services list.

### Appointment Booking

Appointment bookings are saved in the SQLite database. The booking form
validates the selected active service, date, time, full name, and email
before saving a guest appointment.

The staff calendar lists appointments from the database. Staff can confirm
or cancel pending appointments, or cancel confirmed appointments; cancelled
appointments cannot be changed.

### Account Registration and Login

Registration validates usernames and requires passwords of at least eight
characters. Passwords are stored with Werkzeug scrypt hashes, and public
registration always assigns the client role. Successful login stores only the
user ID in the Flask session. Staff-only service management, the staff
calendar, and appointment status updates require a staff account. Clients must
log in to view their own appointments; bookings made while logged in as a
client are associated with that account. Guest booking remains available.

### Database Initialization

Before initializing a fresh database, set both `STAFF_PASSWORD` and
`DEMO_CLIENT_PASSWORD` in the environment using a secure local method, then run
`python -m flask --app app init-db`. The command creates the tables and service
data from `schema.sql`, then creates the seeded client and staff accounts with
Werkzeug scrypt password hashes. The three demo clients share the configured
demo password, but each account receives its own generated hash.

The current schema script drops and recreates its tables. Back up any existing
database before running this command against it. Both passwords are validated
before the reset begins.

### PythonAnywhere Deployment (Week 8 Assignment 8.1)

Configure `SECRET_KEY` in the deployment environment before the Flask
application is imported. The application falls back to `"dev"` only as a
development convenience; do not rely on that fallback for a deployed site or
commit a real secret to the repository.

The SQLite database path is an absolute path named `salon.sqlite` inside
Flask's instance folder. On PythonAnywhere, keep the project instance folder
private and writable by the web app. The `.gitignore` excludes `.venv/`,
`instance/`, and Python `__pycache__/` directories.

The fictional seeded accounts are created only when the database is
initialized. Set both `DEMO_CLIENT_PASSWORD` and `STAFF_PASSWORD` securely in
the environment for the initialization command:

```bash
python -m flask --app app init-db
```

`DEMO_CLIENT_PASSWORD` is shared by the three seeded demo clients, and
`STAFF_PASSWORD` is used for the seeded `staff` account. These variables are
not required for ordinary app startup. `init-db` drops and recreates the
schema, so run it only when setting up a new database or after making a backup
and intentionally resetting an existing one.