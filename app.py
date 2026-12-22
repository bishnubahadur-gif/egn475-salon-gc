# Import Flask to build a simple web application.
import os
import re
import sqlite3
from functools import wraps
from decimal import Decimal, InvalidOperation
from datetime import date, datetime

import db
from db import get_db
from flask import Flask, render_template, abort, redirect, request, url_for, flash, session, g
from werkzeug.security import check_password_hash, generate_password_hash

# Create the Flask application with its templates and static folders.
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev")
app.config["DATABASE"] = os.path.abspath(
    os.path.join(app.instance_path, "salon.sqlite")
)
os.makedirs(app.instance_path, exist_ok=True)
db.init_app(app)


@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    g.user = None

    if user_id is not None:
        g.user = get_db().execute(
            "SELECT id, username, role FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        if g.user is None:
            session.clear()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def staff_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        if g.user["role"] != "staff":
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


# Sample salon services for the Flask prototype.
# All prices are stored in cents.
SAMPLE_SERVICES = [
    {"id": 1, "name": "Haircut", "category": "Hair", "price_cents": 3500, "duration": 45},
    {"id": 2, "name": "Hair Coloring", "category": "Hair", "price_cents": 9000, "duration": 120},
    {"id": 3, "name": "Hair Styling", "category": "Styling", "price_cents": 5000, "duration": 60},
    {"id": 4, "name": "Hair Wash", "category": "Hair Care", "price_cents": 2000, "duration": 30},
    {"id": 5, "name": "Deep Conditioning", "category": "Treatment", "price_cents": 4500, "duration": 45},
    {"id": 6, "name": "Blow Dry", "category": "Styling", "price_cents": 3000, "duration": 30},
]
APPOINTMENT_STATUS_TRANSITIONS = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"cancelled"},
    "cancelled": set()
}
MAX_PRICE_CENTS = (1 << 63) - 1

# This route opens the home page when someone visits the main URL.
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=("GET", "POST"))
def register():
    username = ""
    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if re.fullmatch(r"[A-Za-z0-9_]{3,32}", username) is None:
            error = (
                "Username must be 3-32 characters and contain only "
                "letters, numbers, and underscores."
            )
        elif not password.strip():
            error = "Password cannot consist only of whitespace."
        elif len(password) < 8:
            error = "Password must be at least 8 characters long."

        if error is not None:
            return render_template(
                "register.html",
                username=username,
                error=error
            ), 400

        connection = get_db()
        try:
            connection.execute(
                "INSERT INTO users (username, password_hash, role) "
                "VALUES (?, ?, ?)",
                (
                    username,
                    generate_password_hash(password, method="scrypt"),
                    "client"
                )
            )
            connection.commit()
        except sqlite3.IntegrityError:
            connection.rollback()
            return render_template(
                "register.html",
                username=username,
                error="That username is taken"
            ), 400

        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template(
        "register.html",
        username=username,
        error=error
    )


@app.route("/login", methods=("GET", "POST"))
def login():
    username = ""
    error = None

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT id, password_hash FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            return render_template(
                "login.html",
                username=username,
                error="Incorrect username or password"
            ), 401

        session.clear()
        session["user_id"] = user["id"]
        return redirect(url_for("home"))

    return render_template(
        "login.html",
        username=username,
        error=error
    )


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# This route opens the About page when someone visits /about.
@app.route("/about")
def about():
    # Display information about the salon and its services.
    return "Nexa Salon provides haircuts, coloring, and styling with convenient appointment booking."
# Display the salon's available services.
@app.route("/services")
def services():
    search = request.args.get("search", "").strip()
    if search:
        search_pattern = "%{}%".format(search)
        services = get_db().execute(
            "SELECT id, name, category, price_cents, duration_minutes, "
            "duration_minutes AS duration "
            "FROM services WHERE active = 1 "
            "AND (name LIKE ? COLLATE NOCASE "
            "OR category LIKE ? COLLATE NOCASE) ORDER BY name",
            (search_pattern, search_pattern)
        ).fetchall()
    else:
        services = get_db().execute(
            "SELECT id, name, category, price_cents, duration_minutes, "
            "duration_minutes AS duration "
            "FROM services WHERE active = 1 ORDER BY name"
        ).fetchall()

    return render_template(
        "services.html",
        services=services,
        search=search
    )
# Display one salon service using its ID.
@app.route("/services/<int:service_id>")
def service_detail(service_id):
    service = get_db().execute(
        "SELECT id, name, category, price_cents, duration_minutes, "
        "duration_minutes AS duration "
        "FROM services WHERE id = ?",
        (service_id,)
    ).fetchone()

    if service is None:
        abort(404, description="Service not found")

    return render_template("service_detail.html", service=service)


def validate_service(form):
    form_data = {
        "name": form.get("name", ""),
        "category": form.get("category", ""),
        "duration_minutes": form.get("duration_minutes", ""),
        "price": form.get("price", "")
    }
    name = form_data["name"].strip()
    category = form_data["category"].strip()

    if not name:
        return form_data, None, "Service name is required."
    if len(name) > 80:
        return form_data, None, "Service name cannot exceed 80 characters."
    if not category:
        return form_data, None, "Service category is required."

    try:
        duration_minutes = int(form_data["duration_minutes"])
    except ValueError:
        return form_data, None, "Duration must be between 15 and 240 minutes."

    if not 15 <= duration_minutes <= 240:
        return form_data, None, "Duration must be between 15 and 240 minutes."

    try:
        price = Decimal(form_data["price"])
    except InvalidOperation:
        return form_data, None, "Price must be a valid amount greater than $0.00."

    if not price.is_finite() or price <= 0:
        return form_data, None, "Price must be a valid amount greater than $0.00."

    if price > Decimal(MAX_PRICE_CENTS) / Decimal(100):
        return form_data, None, "Price exceeds the maximum supported amount."

    price_cents = int(price * 100)
    if price_cents <= 0:
        return form_data, None, "Price must be at least $0.01."

    values = {
        "name": name,
        "category": category,
        "duration_minutes": duration_minutes,
        "price_cents": price_cents
    }
    return form_data, values, None


@app.route("/services/<int:service_id>/edit", methods=("GET", "POST"))
@staff_required
def edit_service(service_id):
    connection = get_db()
    service = connection.execute(
        "SELECT id, name, category, price_cents, duration_minutes "
        "FROM services WHERE id = ?",
        (service_id,)
    ).fetchone()

    if service is None:
        abort(404, description="Service not found")

    form_data = {
        "name": service["name"],
        "category": service["category"],
        "duration_minutes": str(service["duration_minutes"]),
        "price": "{:.2f}".format(service["price_cents"] / 100)
    }
    error = None

    if request.method == "POST":
        form_data, values, error = validate_service(request.form)
        if error is not None:
            return render_template(
                "service_edit.html",
                service=service,
                form_data=form_data,
                error=error
            ), 400

        connection.execute(
            "UPDATE services "
            "SET name = ?, category = ?, duration_minutes = ?, price_cents = ? "
            "WHERE id = ?",
            (
                values["name"],
                values["category"],
                values["duration_minutes"],
                values["price_cents"],
                service_id
            )
        )
        connection.commit()
        flash("Service updated successfully.", "success")
        return redirect(url_for("services"))

    return render_template(
        "service_edit.html",
        service=service,
        form_data=form_data,
        error=error
    )


@app.route("/services/<int:service_id>/delete", methods=("POST",))
@staff_required
def delete_service(service_id):
    connection = get_db()
    service = connection.execute(
        "SELECT id FROM services WHERE id = ?",
        (service_id,)
    ).fetchone()

    if service is None:
        abort(404, description="Service not found")

    appointment = connection.execute(
        "SELECT 1 FROM appointments WHERE service_id = ? LIMIT 1",
        (service_id,)
    ).fetchone()
    if appointment is not None:
        flash(
            "Cannot delete a service that has existing appointments.",
            "error"
        )
        return redirect(url_for("services"))

    connection.execute(
        "DELETE FROM services WHERE id = ?",
        (service_id,)
    )
    connection.commit()
    flash("Service deleted successfully.", "success")
    return redirect(url_for("services"))


@app.route("/admin/services/new", methods=("GET", "POST"))
@staff_required
def new_service():
    if request.method == "POST":
        form_data, values, error = validate_service(request.form)
        if error is not None:
            return render_template(
                "service_new.html",
                form_data=form_data,
                error=error
            ), 400

        connection = get_db()
        connection.execute(
            "INSERT INTO services "
            "(name, category, duration_minutes, price_cents) "
            "VALUES (?, ?, ?, ?)",
            (
                values["name"],
                values["category"],
                values["duration_minutes"],
                values["price_cents"]
            )
        )
        connection.commit()

        return redirect(url_for("services"))

    return render_template(
        "service_new.html",
        form_data={
            "name": "",
            "category": "",
            "duration_minutes": "",
            "price": ""
        },
        error=None
    )


def validate_booking(form, connection):
    form_data = {
        "service": form.get("service", ""),
        "date": form.get("date", ""),
        "time": form.get("time", ""),
        "name": form.get("name", ""),
        "email": form.get("email", "")
    }

    try:
        service_id = int(form_data["service"])
    except ValueError:
        return form_data, None, "Please select a valid service."

    if not 1 <= service_id <= (1 << 63) - 1:
        return form_data, None, "Please select a valid service."

    service = connection.execute(
        "SELECT id FROM services WHERE id = ? AND active = 1",
        (service_id,)
    ).fetchone()
    if service is None:
        return form_data, None, "Please select an available service."

    current_datetime = datetime.now()
    try:
        appointment_date = datetime.strptime(form_data["date"], "%Y-%m-%d").date()
    except ValueError:
        return form_data, None, "Enter a valid appointment date."
    if appointment_date.strftime("%Y-%m-%d") != form_data["date"]:
        return form_data, None, "Enter a valid appointment date."
    if appointment_date < current_datetime.date():
        return form_data, None, "Appointment date cannot be in the past."

    try:
        appointment_time = datetime.strptime(form_data["time"], "%H:%M").time()
    except ValueError:
        return form_data, None, "Enter a valid appointment time."
    if appointment_time.strftime("%H:%M") != form_data["time"]:
        return form_data, None, "Enter a valid appointment time."
    if datetime.combine(appointment_date, appointment_time) <= current_datetime:
        return form_data, None, "Appointment date and time must be in the future."

    name = form_data["name"].strip()
    if not name:
        return form_data, None, "Full name is required."
    if len(name) > 100:
        return form_data, None, "Full name cannot exceed 100 characters."

    email = form_data["email"].strip()
    if len(email) > 254 or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is None:
        return form_data, None, "Enter a valid email address."

    values = {
        "service_id": service_id,
        "date": form_data["date"],
        "time": form_data["time"],
        "name": name,
        "email": email
    }
    return form_data, values, None


@app.route("/book", methods=("GET", "POST"))
def book():
    connection = get_db()
    form_data = {
        "service": "",
        "date": "",
        "time": "",
        "name": "",
        "email": ""
    }
    error = None

    if request.method == "POST":
        form_data, values, error = validate_booking(request.form, connection)
        if error is not None:
            services = connection.execute(
                "SELECT id, name, price_cents FROM services "
                "WHERE active = 1 ORDER BY name"
            ).fetchall()
            return render_template(
                "book.html",
                services=services,
                form_data=form_data,
                error=error
            ), 400

        connection.execute("BEGIN IMMEDIATE")
        existing_appointment = connection.execute(
            "SELECT 1 FROM appointments "
            "WHERE service_id = ? AND date = ? AND time = ? "
            "AND status IN (?, ?) LIMIT 1",
            (
                values["service_id"],
                values["date"],
                values["time"],
                "pending",
                "confirmed"
            )
        ).fetchone()
        if existing_appointment is not None:
            connection.rollback()
            services = connection.execute(
                "SELECT id, name, price_cents FROM services "
                "WHERE active = 1 ORDER BY name"
            ).fetchall()
            return render_template(
                "book.html",
                services=services,
                form_data=form_data,
                error=(
                    "That appointment time is already booked. "
                    "Please choose another time."
                )
            ), 400

        connection.execute(
            "INSERT INTO appointments "
            "(user_id, service_id, client_name, client_email, date, time) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                (
                    g.user["id"]
                    if g.user is not None and g.user["role"] == "client"
                    else None
                ),
                values["service_id"],
                values["name"],
                values["email"],
                values["date"],
                values["time"]
            )
        )
        connection.commit()
        flash("Your appointment booking was submitted successfully.", "success")
        if g.user is not None and g.user["role"] == "client":
            return redirect(url_for("appointments"))
        return redirect(url_for("book"))

    services = connection.execute(
        "SELECT id, name, price_cents FROM services "
        "WHERE active = 1 ORDER BY name"
    ).fetchall()
    return render_template(
        "book.html",
        services=services,
        form_data=form_data,
        error=error
    )

# Display appointments stored in the database on the staff calendar.
@app.route("/calendar")
@staff_required
def calendar():
    appointments = get_db().execute(
        "SELECT a.id, a.client_name AS client, "
        "COALESCE(s.name, 'Unknown service') AS service, "
        "a.date, a.time, a.status, 'Unassigned' AS stylist "
        "FROM appointments AS a "
        "LEFT JOIN services AS s ON s.id = a.service_id "
        "ORDER BY a.date, a.time, a.id"
    ).fetchall()

    return render_template(
        "calendar.html",
        appointments=appointments
    )


@app.route("/appointments/<int:appointment_id>/status", methods=("POST",))
@staff_required
def update_appointment_status(appointment_id):
    connection = get_db()
    appointment = connection.execute(
        "SELECT status FROM appointments WHERE id = ?",
        (appointment_id,)
    ).fetchone()

    if appointment is None:
        abort(404, description="Appointment not found")

    new_status = request.form.get("status", "")
    allowed_transitions = APPOINTMENT_STATUS_TRANSITIONS.get(
        appointment["status"],
        set()
    )
    if new_status not in allowed_transitions:
        abort(400, description="Invalid appointment status transition")

    connection.execute(
        "UPDATE appointments SET status = ? WHERE id = ?",
        (new_status, appointment_id)
    )
    connection.commit()
    flash(
        "Appointment status updated to {}.".format(new_status.title()),
        "success"
    )
    return redirect(url_for("calendar"))

@app.route("/appointments")
@login_required
def appointments():
    appointments = get_db().execute(
        "SELECT a.id, a.client_name AS client, s.name AS service, "
        "a.date, a.time, a.status, "
        "CASE WHEN a.status IN ('pending', 'confirmed') "
        "AND datetime(a.date || ' ' || a.time) > datetime('now', 'localtime') "
        "THEN 1 ELSE 0 END AS can_cancel "
        "FROM appointments AS a "
        "JOIN services AS s ON s.id = a.service_id "
        "WHERE a.user_id = ? ORDER BY a.date, a.time, a.id",
        (g.user["id"],)
    ).fetchall()
    return render_template(
        "appointments.html",
        appointments=appointments
    )


@app.route("/appointments/<int:appointment_id>/cancel", methods=("POST",))
@login_required
def cancel_appointment(appointment_id):
    if g.user["role"] != "client":
        abort(403)

    connection = get_db()
    appointment = connection.execute(
        "SELECT status, date, time FROM appointments "
        "WHERE id = ? AND user_id = ?",
        (appointment_id, g.user["id"])
    ).fetchone()
    if appointment is None:
        abort(404, description="Appointment not found")

    if appointment["status"] not in {"pending", "confirmed"}:
        flash("This appointment is no longer eligible for cancellation.", "error")
        return redirect(url_for("appointments"))

    appointment_datetime = datetime.strptime(
        "{} {}".format(appointment["date"], appointment["time"]),
        "%Y-%m-%d %H:%M"
    )
    if appointment_datetime <= datetime.now():
        flash("Past appointments cannot be cancelled.", "error")
        return redirect(url_for("appointments"))

    updated = connection.execute(
        "UPDATE appointments SET status = ? "
        "WHERE id = ? AND user_id = ? "
        "AND status IN (?, ?) "
        "AND datetime(date || ' ' || time) > datetime(?)",
        (
            "cancelled",
            appointment_id,
            g.user["id"],
            "pending",
            "confirmed",
            datetime.now().isoformat(sep=" ")
        )
    )
    connection.commit()
    if updated.rowcount != 1:
        flash("This appointment is no longer eligible for cancellation.", "error")
        return redirect(url_for("appointments"))

    flash("Your appointment was cancelled successfully.", "success")
    return redirect(url_for("appointments"))


# Display a custom 404 error page.
@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(403)
def forbidden(error):
    return render_template("403.html"), 403