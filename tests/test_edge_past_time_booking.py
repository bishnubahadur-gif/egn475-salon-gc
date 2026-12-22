from datetime import date, datetime, timedelta

import db
import pytest


def test_elapsed_time_today_is_rejected_without_saving_booking(
    app,
    client,
    login
):
    now = datetime.now()
    if now.hour == 0 and now.minute == 0:
        pytest.skip("No earlier minute is available just after midnight.")
    past_time = (
        "00:00"
        if now.hour == 0 and now.minute > 0
        else (now - timedelta(minutes=1)).strftime("%H:%M")
    )
    login()
    email = "past-time@example.test"
    response = client.post(
        "/book",
        data={
            "service": "1",
            "date": date.today().isoformat(),
            "time": past_time,
            "name": "Jamie Chen",
            "email": email
        }
    )

    with app.app_context():
        saved_count = db.get_db().execute(
            "SELECT COUNT(*) FROM appointments WHERE client_email = ?",
            (email,)
        ).fetchone()[0]

    assert response.status_code == 400 and saved_count == 0, (
        "Expected HTTP 400 with no saved booking; got HTTP {} and {} saved."
        .format(response.status_code, saved_count)
    )
    assert b'role="alert"' in response.data
    assert b"Appointment date and time must be in the future." in response.data
    assert b'name="date" value="' + date.today().isoformat().encode() + b'"' in response.data
    assert b'name="time" value="' + past_time.encode() + b'"' in response.data
    assert b'name="name" value="Jamie Chen"' in response.data
    assert b'name="email" value="past-time@example.test"' in response.data
