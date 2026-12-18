import os
import tempfile
import unittest

import db
from app import app
from werkzeug.security import check_password_hash


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database = app.config["DATABASE"]
        app.config["DATABASE"] = os.path.join(self.temp_dir.name, "salon.sqlite")
        with app.app_context():
            db.init_db()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.close_db()
        app.config["DATABASE"] = self.original_database
        self.temp_dir.cleanup()

    def register(self, username="client_test", password="client-password"):
        return self.client.post(
            "/register",
            data={"username": username, "password": password}
        )

    def test_registration_hashes_password_and_forces_client_role(self):
        response = self.client.post(
            "/register",
            data={
                "username": "client_test",
                "password": "passw0rd",
                "role": "staff"
            }
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login")
        with app.app_context():
            user = db.get_db().execute(
                "SELECT id, password_hash, role FROM users WHERE username = ?",
                ("client_test",)
            ).fetchone()
        self.assertEqual(user["role"], "client")
        self.assertTrue(user["password_hash"].startswith("scrypt:"))
        self.assertTrue(check_password_hash(user["password_hash"], "passw0rd"))

    def test_duplicate_username_displays_message(self):
        first_response = self.register()
        duplicate_response = self.register()

        self.assertEqual(first_response.status_code, 302)
        self.assertEqual(duplicate_response.status_code, 400)
        self.assertIn(b"That username is taken", duplicate_response.data)

    def test_short_password_is_rejected(self):
        response = self.register(password="1234567")

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Password must be at least 8 characters long.", response.data)
        with app.app_context():
            user_count = db.get_db().execute(
                "SELECT COUNT(*) FROM users"
            ).fetchone()[0]
        self.assertEqual(user_count, 0)

    def test_invalid_username_is_rejected(self):
        response = self.register(username="bad name")

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Username must be 3-32 characters", response.data)

    def test_valid_login_clears_session_and_stores_only_user_id(self):
        self.register()
        with self.client.session_transaction() as session:
            session["stale_value"] = "remove me"

        response = self.client.post(
            "/login",
            data={"username": "client_test", "password": "client-password"}
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/")
        with app.app_context():
            user_id = db.get_db().execute(
                "SELECT id FROM users WHERE username = ?",
                ("client_test",)
            ).fetchone()["id"]
        with self.client.session_transaction() as session:
            self.assertEqual(dict(session), {"user_id": user_id})

    def test_invalid_login_displays_generic_message(self):
        self.register()

        for username, password in (
            ("client_test", "incorrect-password"),
            ("unknown_user", "client-password")
        ):
            with self.subTest(username=username):
                response = self.client.post(
                    "/login",
                    data={"username": username, "password": password}
                )
                self.assertEqual(response.status_code, 401)
                self.assertIn(b"Incorrect username or password", response.data)
                with self.client.session_transaction() as session:
                    self.assertNotIn("user_id", session)

    def test_logout_clears_session_and_redirects_home(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 123
            session["extra"] = "remove me"

        response = self.client.get("/logout")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/")
        with self.client.session_transaction() as session:
            self.assertEqual(dict(session), {})


if __name__ == "__main__":
    unittest.main()
