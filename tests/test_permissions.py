import os
import tempfile
import unittest
from datetime import date, timedelta

import db
from app import app


class PermissionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database = app.config["DATABASE"]
        app.config["DATABASE"] = os.path.join(self.temp_dir.name, "salon.sqlite")
        with app.app_context():
            db.init_db()
            db.seed_users_and_appointments(
                "permission-demo-password",
                "permission-staff-password"
            )
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.close_db()
        app.config["DATABASE"] = self.original_database
        self.temp_dir.cleanup()

    def login_as(self, user_id):
        with self.client.session_transaction() as session:
            session.clear()
            session["user_id"] = user_id

    def test_guest_direct_access_to_protected_routes_redirects_to_login(self):
        protected_requests = (
            ("GET", "/calendar"),
            ("POST", "/appointments/1/status"),
            ("GET", "/admin/services/new"),
            ("GET", "/services/1/edit"),
            ("POST", "/services/6/delete"),
            ("GET", "/appointments")
        )
        for method, path in protected_requests:
            with self.subTest(method=method, path=path):
                response = self.client.open(path, method=method)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.headers["Location"], "/login")

    def test_client_cannot_access_staff_routes_even_with_spoofed_role(self):
        self.login_as(1)
        with self.client.session_transaction() as session:
            session["role"] = "staff"

        staff_requests = (
            ("GET", "/calendar"),
            ("POST", "/appointments/1/status"),
            ("GET", "/admin/services/new"),
            ("GET", "/services/1/edit"),
            ("POST", "/services/6/delete")
        )
        for method, path in staff_requests:
            with self.subTest(method=method, path=path):
                response = self.client.open(path, method=method)
                self.assertEqual(response.status_code, 403)
                self.assertIn(b"Access Denied", response.data)

    def test_client_only_sees_appointments_belonging_to_their_account(self):
        self.login_as(1)

        response = self.client.get("/appointments")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Maya Patel", response.data)
        self.assertNotIn(b"Jordan Lee", response.data)
        self.assertNotIn(b"Sofia Garcia", response.data)

    def test_client_booking_is_associated_with_authenticated_user(self):
        self.login_as(1)
        response = self.client.post(
            "/book",
            data={
                "service": "1",
                "date": (date.today() + timedelta(days=1)).isoformat(),
                "time": "10:30",
                "name": "Maya Patel",
                "email": "maya@example.com"
            }
        )

        self.assertEqual(response.status_code, 302)
        with app.app_context():
            appointment = db.get_db().execute(
                "SELECT user_id FROM appointments "
                "WHERE client_email = ? ORDER BY id DESC LIMIT 1",
                ("maya@example.com",)
            ).fetchone()
        self.assertEqual(appointment["user_id"], 1)

    def test_navigation_matches_guest_client_and_staff_roles(self):
        guest_response = self.client.get("/")
        self.assertIn(b'href="/login">Log in</a>', guest_response.data)
        self.assertIn(b'href="/register">Register</a>', guest_response.data)
        self.assertNotIn(b'href="/calendar">Staff Calendar</a>', guest_response.data)

        self.login_as(1)
        client_response = self.client.get("/")
        self.assertIn(b'href="/appointments">My Appointments</a>', client_response.data)
        self.assertNotIn(b'href="/admin/services/new">Add Service</a>', client_response.data)

        self.login_as(4)
        staff_response = self.client.get("/")
        self.assertIn(b'href="/calendar">Staff Calendar</a>', staff_response.data)
        self.assertIn(b'href="/admin/services/new">Add Service</a>', staff_response.data)
        self.assertNotIn(b'href="/appointments">My Appointments</a>', staff_response.data)


if __name__ == "__main__":
    unittest.main()
