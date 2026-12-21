import os
import tempfile
import unittest
from datetime import date, timedelta

import db
from app import app


class BookingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "salon.sqlite")
        self.original_database = app.config["DATABASE"]
        app.config["DATABASE"] = self.database_path
        with app.app_context():
            db.init_db()
            self.initial_appointments = db.get_db().execute(
                "SELECT COUNT(*) FROM appointments"
            ).fetchone()[0]
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.close_db()
        app.config["DATABASE"] = self.original_database
        self.temp_dir.cleanup()

    def valid_booking(self):
        return {
            "service": "1",
            "date": (date.today() + timedelta(days=1)).isoformat(),
            "time": "10:30",
            "name": "Taylor Morgan",
            "email": "taylor@example.com"
        }

    def test_booking_is_saved_and_redirects_with_success(self):
        response = self.client.post(
            "/book",
            data=self.valid_booking(),
            follow_redirects=True
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your appointment booking was submitted successfully.", response.data)
        with app.app_context():
            appointment = db.get_db().execute(
                "SELECT user_id, service_id, client_name, client_email, date, time "
                "FROM appointments WHERE client_email = ?",
                ("taylor@example.com",)
            ).fetchone()
        self.assertIsNone(appointment["user_id"])
        self.assertEqual(appointment["service_id"], 1)
        self.assertEqual(appointment["client_name"], "Taylor Morgan")
        self.assertEqual(appointment["client_email"], "taylor@example.com")
        self.assertEqual(appointment["time"], "10:30")

    def test_authenticated_client_booking_redirects_to_appointments(self):
        with app.app_context():
            cursor = db.get_db().execute(
                "INSERT INTO users (username, password_hash, role) "
                "VALUES (?, ?, ?)",
                ("booking_client", "test-hash", "client")
            )
            db.get_db().commit()
            user_id = cursor.lastrowid

        with self.client.session_transaction() as session:
            session["user_id"] = user_id

        response = self.client.post(
            "/book",
            data=self.valid_booking()
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/appointments")
        appointments_page = self.client.get(response.headers["Location"])
        self.assertEqual(appointments_page.status_code, 200)
        self.assertIn(
            b"Your appointment booking was submitted successfully.",
            appointments_page.data
        )
        self.assertIn(b"Taylor Morgan", appointments_page.data)
        self.assertIn(b"Haircut", appointments_page.data)
        self.assertIn(b"Pending", appointments_page.data)
        with app.app_context():
            appointment = db.get_db().execute(
                "SELECT user_id, status FROM appointments WHERE client_email = ?",
                ("taylor@example.com",)
            ).fetchone()
        self.assertEqual(appointment["user_id"], user_id)
        self.assertEqual(appointment["status"], "pending")

    def test_invalid_booking_is_rejected_and_values_are_preserved(self):
        invalid_cases = (
            ("service", "9999"),
            ("date", (date.today() - timedelta(days=1)).isoformat()),
            ("time", "not-a-time"),
            ("name", "   "),
            ("email", "not-an-email")
        )
        for field, invalid_value in invalid_cases:
            with self.subTest(field=field):
                booking = self.valid_booking()
                booking[field] = invalid_value
                response = self.client.post("/book", data=booking)

                self.assertEqual(response.status_code, 400)
                self.assertIn(b'name="date" value="' + booking["date"].encode() + b'"', response.data)
                self.assertIn(b'name="time" value="' + booking["time"].encode() + b'"', response.data)
                self.assertIn(b'name="name" value="' + booking["name"].encode() + b'"', response.data)
                self.assertIn(b'name="email" value="' + booking["email"].encode() + b'"', response.data)
                if field != "service":
                    self.assertRegex(response.data, rb'<option value="1"\s+selected>')

        with app.app_context():
            count = db.get_db().execute(
                "SELECT COUNT(*) FROM appointments"
            ).fetchone()[0]
        self.assertEqual(count, self.initial_appointments)


if __name__ == "__main__":
    unittest.main()
