from datetime import date, timedelta

import db
import pytest


def test_oversized_service_id_is_rejected_without_saving_booking(
    app,
    client,
    login,
    monkeypatch
):
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    login()
    email = "oversized-service@example.test"
    appointment_date = (date.today() + timedelta(days=30)).isoformat()
    form_data = {
        "service": "9" * 500,
        "date": appointment_date,
        "time": "13:30",
        "name": "Alex Rivera",
        "email": email
    }
    response = client.post(
        "/book",
        data=form_data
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
    assert b"Please select" in response.data
    assert (
        b'name="date" value="' + appointment_date.encode() + b'"'
        in response.data
    )
    assert b'name="time" value="13:30"' in response.data
    assert b'name="name" value="Alex Rivera"' in response.data
    assert b'name="email" value="' + email.encode() + b'"' in response.data
