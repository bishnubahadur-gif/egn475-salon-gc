from datetime import date, timedelta

import db


def test_home_page_returns_200(client):
    response = client.get("/")
    assert response.status_code == 200


def test_services_page_returns_200(client):
    response = client.get("/services")

    assert response.status_code == 200
    assert b"Our Services" in response.data


def test_logged_in_client_booking_is_saved(app, client, login):
    login_response = login()
    assert login_response.status_code == 302
    with client.session_transaction() as session:
        user_id = session["user_id"]

    appointment_date = (date.today() + timedelta(days=30)).isoformat()
    response = client.post(
        "/book",
        data={
            "service": "1",
            "date": appointment_date,
            "time": "13:30",
            "name": "Alex Rivera",
            "email": "alex.rivera@example.test"
        }
    )

    assert response.status_code == 302
    with app.app_context():
        appointment = db.get_db().execute(
            "SELECT user_id, service_id, client_name, client_email, date, time, status "
            "FROM appointments WHERE client_email = ?",
            ("alex.rivera@example.test",)
        ).fetchone()

    assert appointment is not None
    assert appointment["user_id"] == user_id
    assert appointment["service_id"] == 1
    assert appointment["client_name"] == "Alex Rivera"
    assert appointment["date"] == appointment_date
    assert appointment["time"] == "13:30"
    assert appointment["status"] == "pending"


def test_successful_client_booking_redirects_to_my_appointments(client, login):
    login_response = login()
    assert login_response.status_code == 302

    response = client.post(
        "/book",
        data={
            "service": "2",
            "date": (date.today() + timedelta(days=45)).isoformat(),
            "time": "15:00",
            "name": "Jamie Chen",
            "email": "jamie.chen@example.test"
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"] == "/appointments"
    page = client.get(response.headers["Location"])
    assert page.status_code == 200
    assert b"Jamie Chen" in page.data
    assert b"Pending" in page.data


def test_logged_in_staff_can_access_calendar(client, login):
    login_response = login("test_staff", "test-staff-password")
    assert login_response.status_code == 302

    response = client.get("/calendar")

    assert response.status_code == 200
    assert b"Staff Calendar" in response.data