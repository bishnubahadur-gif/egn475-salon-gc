import os
import tempfile
import unittest
from datetime import date, timedelta

import db
from app import app


class AppointmentCancellationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database = app.config["DATABASE"]
        app.config["DATABASE"] = os.path.join(self.temp_dir.name, "salon.sqlite")
        with app.app_context():
            db.init_db()
            db.seed_users_and_appointments(
                "cancellation-demo-password",
                "cancellation-staff-password"
            )
        self.client = app.test_client()
        self.login_as(1)

    def tearDown(self):
        with app.app_context():
            db.close_db()
        app.config["DATABASE"] = self.original_database
        self.temp_dir.cleanup()

    def login_as(self, user_id):
        with self.client.session_transaction() as session:
            session.clear()
            session["user_id"] = user_id

    def create_appointment(self, user_id=1, status="pending", appointment_date=None):
        if appointment_date is None:
            appointment_date = (date.today() + timedelta(days=2)).isoformat()

        with app.app_context():
            cursor = db.get_db().execute(
                "INSERT INTO appointments "
                "(user_id, service_id, client_name, client_email, date, time, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    user_id,
                    1,
                    "Cancellation Test Client",
                    "cancellation@example.com",
                    appointment_date,
                    "23:59",
                    status
                )
            )
            db.get_db().commit()
            return cursor.lastrowid

    def appointment_status(self, appointment_id):
        with app.app_context():
            return db.get_db().execute(
                "SELECT status FROM appointments WHERE id = ?",
                (appointment_id,)
            ).fetchone()["status"]

    def test_owner_can_cancel_upcoming_pending_and_confirmed_appointments(self):
        for status in ("pending", "confirmed"):
            with self.subTest(status=status):
                appointment_id = self.create_appointment(status=status)
                response = self.client.post(
                    "/appointments/{}/cancel".format(appointment_id),
                    follow_redirects=True
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Your appointment was cancelled successfully.", response.data)
                self.assertEqual(self.appointment_status(appointment_id), "cancelled")

    def test_past_and_ineligible_appointments_cannot_be_cancelled(self):
        ineligible_appointments = (
            (
                self.create_appointment(
                    status="pending",
                    appointment_date=(date.today() - timedelta(days=1)).isoformat()
                ),
                "Past appointments cannot be cancelled.",
                "pending"
            ),
            (
                self.create_appointment(status="cancelled"),
                "This appointment is no longer eligible for cancellation.",
                "cancelled"
            ),
            (
                self.create_appointment(status="completed"),
                "This appointment is no longer eligible for cancellation.",
                "completed"
            )
        )

        for appointment_id, expected_message, original_status in ineligible_appointments:
            with self.subTest(appointment_id=appointment_id):
                response = self.client.post(
                    "/appointments/{}/cancel".format(appointment_id),
                    follow_redirects=True
                )
                self.assertEqual(response.status_code, 200)
                self.assertIn(expected_message.encode(), response.data)
                self.assertEqual(
                    self.appointment_status(appointment_id),
                    original_status
                )

    def test_guest_staff_and_other_clients_cannot_cancel_appointment(self):
        appointment_id = self.create_appointment(user_id=2)
        path = "/appointments/{}/cancel".format(appointment_id)

        self.client.get("/logout")
        guest_response = self.client.post(path)
        self.assertEqual(guest_response.status_code, 302)
        self.assertEqual(guest_response.headers["Location"], "/login")

        self.login_as(4)
        staff_response = self.client.post(path)
        self.assertEqual(staff_response.status_code, 403)

        self.login_as(1)
        other_client_response = self.client.post(path)
        self.assertEqual(other_client_response.status_code, 404)
        self.assertEqual(self.appointment_status(appointment_id), "pending")

    def test_cancel_route_is_post_only_and_button_is_only_for_eligible_appointments(self):
        eligible_id = self.create_appointment()
        past_id = self.create_appointment(
            appointment_date=(date.today() - timedelta(days=1)).isoformat()
        )
        response = self.client.get("/appointments")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Cancel Appointment", response.data)
        self.assertIn(
            ('action="/appointments/{}/cancel"'.format(eligible_id)).encode(),
            response.data
        )
        self.assertNotIn(
            ('action="/appointments/{}/cancel"'.format(past_id)).encode(),
            response.data
        )
        self.assertEqual(
            self.client.get(
                "/appointments/{}/cancel".format(eligible_id)
            ).status_code,
            405
        )


if __name__ == "__main__":
    unittest.main()
