
from datetime import date, timedelta

import db


def valid_booking(email):
    today = date.today()
    future_date = today + timedelta(
        days=14 + (7 - today.weekday()) % 7
    )
    return {
        "service": "1",
        "date": future_date.isoformat(),
        "time": "10:00",
        "name": "Test Client",
        "email": email
    }


def booking_count(app, email):
    with app.app_context():
        return db.get_db().execute(
            "SELECT COUNT(*) FROM appointments WHERE client_email = ?",
            (email,)
        ).fetchone()[0]


# EDGE CASE (mine): whitespace is not a valid client name.
def test_blank_client_name_rejected(app, client, login):
    login()
    form = valid_booking("blank@example.test")
    form["name"] = "   "
    client.post("/book", data=form)
    assert booking_count(app, form["email"]) == 0


# EDGE CASE (mine): appointments cannot be booked in the past.
def test_past_appointment_date_rejected(app, client, login):
    login()
    form = valid_booking("past@example.test")
    form["date"] = (
        date.today() - timedelta(days=1)
    ).isoformat()
    client.post("/book", data=form)
    assert booking_count(app, form["email"]) == 0


# EDGE CASE (mine): clients must not access staff-only pages.
def test_client_cannot_access_staff_calendar(client, login):
    login()
    response = client.get("/calendar")
    assert response.status_code == 403
    assert b"Access Denied" in response.data


# EDGE CASE (mine): prevent double booking the same appointment slot.
def test_duplicate_appointment_slot_rejected(app, client, login):
    login()
    first = valid_booking("first@example.test")
    second = valid_booking("second@example.test")

    client.post("/book", data=first)
    assert booking_count(app, first["email"]) == 1

    client.post("/book", data=second)
    assert booking_count(app, second["email"]) == 0
