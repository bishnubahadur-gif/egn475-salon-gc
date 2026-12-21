import os
import tempfile
import unittest

import db
from app import app


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "salon.sqlite")
        self.original_database = app.config["DATABASE"]
        app.config["DATABASE"] = self.database_path
        with app.app_context():
            db.init_db()
            db.seed_users_and_appointments(
                "calendar-demo-password",
                "calendar-staff-password"
            )
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = 4

    def tearDown(self):
        with app.app_context():
            db.close_db()
        app.config["DATABASE"] = self.original_database
        self.temp_dir.cleanup()

    def create_appointment(self, status="pending"):
        with app.app_context():
            cursor = db.get_db().execute(
                "INSERT INTO appointments "
                "(user_id, service_id, client_name, client_email, date, time, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    None,
                    1,
                    "Calendar Database Guest",
                    "calendar@example.com",
                    "2027-01-15",
                    "10:00",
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

    def test_calendar_lists_database_appointments_and_controls(self):
        self.create_appointment("cancelled")

        response = self.client.get("/calendar")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Calendar Database Guest", response.data)
        self.assertIn(b"Haircut", response.data)
        self.assertIn(b"Cancelled", response.data)
        self.assertIn(b"Unassigned", response.data)
        self.assertIn(b'value="confirmed">Confirm', response.data)
        self.assertIn(b'value="cancelled">Cancel', response.data)

    def test_calendar_displays_color_coded_status_badges(self):
        for status in ("confirmed", "pending", "cancelled"):
            self.create_appointment(status)

        response = self.client.get("/calendar")

        self.assertEqual(response.status_code, 200)
        for status in ("Confirmed", "Pending", "Cancelled"):
            with self.subTest(status=status):
                self.assertIn(
                    (
                        'class="status-badge status-badge--{}">'.format(
                            status.lower()
                        )
                    ).encode(),
                    response.data
                )
                self.assertIn(status.encode(), response.data)

    def test_allowed_status_transitions_update_and_redirect(self):
        transitions = (
            ("pending", "confirmed"),
            ("pending", "cancelled"),
            ("confirmed", "cancelled")
        )
        for current_status, new_status in transitions:
            with self.subTest(current=current_status, new=new_status):
                appointment_id = self.create_appointment(current_status)
                response = self.client.post(
                    "/appointments/{}/status".format(appointment_id),
                    data={"status": new_status}
                )

                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.headers["Location"], "/calendar")
                self.assertEqual(self.appointment_status(appointment_id), new_status)

                with self.client:
                    response = self.client.get("/calendar")
                    self.assertIn(
                        "Appointment status updated to {}.".format(
                            new_status.title()
                        ).encode(),
                        response.data
                    )

    def test_invalid_transitions_and_statuses_are_rejected(self):
        invalid_changes = (
            ("pending", "pending"),
            ("confirmed", "pending"),
            ("cancelled", "confirmed"),
            ("pending", "unknown")
        )
        for current_status, new_status in invalid_changes:
            with self.subTest(current=current_status, new=new_status):
                appointment_id = self.create_appointment(current_status)
                response = self.client.post(
                    "/appointments/{}/status".format(appointment_id),
                    data={"status": new_status}
                )

                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    self.appointment_status(appointment_id),
                    current_status
                )

    def test_status_route_is_post_only_and_missing_appointments_return_404(self):
        appointment_id = self.create_appointment()

        get_response = self.client.get(
            "/appointments/{}/status".format(appointment_id)
        )
        missing_response = self.client.post(
            "/appointments/999999/status",
            data={"status": "confirmed"}
        )

        self.assertEqual(get_response.status_code, 405)
        self.assertEqual(missing_response.status_code, 404)
        self.assertEqual(self.appointment_status(appointment_id), "pending")


if __name__ == "__main__":
    unittest.main()
