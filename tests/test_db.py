import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import db
from app import app
from werkzeug.security import check_password_hash


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_database = app.config["DATABASE"]
        app.config["DATABASE"] = os.path.join(self.temp_dir.name, "salon.sqlite")

    def tearDown(self):
        with app.app_context():
            db.close_db()
        app.config["DATABASE"] = self.original_database
        self.temp_dir.cleanup()

    def initialize_database(self, environment):
        with patch.dict(os.environ, environment, clear=True):
            return app.test_cli_runner().invoke(args=["init-db"])

    def test_init_db_seeds_scrypt_hashes_and_preserves_client_relationships(self):
        demo_password = "demo-client-test-password"
        staff_password = "staff-test-password"
        result = self.initialize_database({
            "DEMO_CLIENT_PASSWORD": demo_password,
            "STAFF_PASSWORD": staff_password
        })

        self.assertEqual(result.exit_code, 0, result.output)
        with app.app_context():
            connection = db.get_db()
            users = connection.execute(
                "SELECT id, username, password_hash, role FROM users ORDER BY id"
            ).fetchall()
            appointments = connection.execute(
                "SELECT id, user_id FROM appointments ORDER BY id"
            ).fetchall()
            services_count = connection.execute(
                "SELECT COUNT(*) FROM services"
            ).fetchone()[0]
            foreign_key_violations = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

        self.assertEqual(
            [(user["id"], user["username"], user["role"]) for user in users],
            [
                (1, "maya_patel", "client"),
                (2, "jordan_lee", "client"),
                (3, "sofia_garcia", "client"),
                (4, "staff", "staff")
            ]
        )
        for user in users[:3]:
            self.assertTrue(user["password_hash"].startswith("scrypt:"))
            self.assertTrue(check_password_hash(user["password_hash"], demo_password))
        self.assertTrue(users[3]["password_hash"].startswith("scrypt:"))
        self.assertTrue(check_password_hash(users[3]["password_hash"], staff_password))
        self.assertEqual(
            [(appointment["id"], appointment["user_id"]) for appointment in appointments],
            [(1, 1), (2, 2), (3, 3)]
        )
        self.assertEqual(services_count, 6)
        self.assertEqual(foreign_key_violations, [])

    def test_missing_passwords_fail_before_resetting_database(self):
        with app.app_context():
            db.init_db()
            connection = db.get_db()
            connection.execute(
                "INSERT INTO services "
                "(name, category, price_cents, duration_minutes) "
                "VALUES (?, ?, ?, ?)",
                ("Keep Me", "Test", 1000, 30)
            )
            connection.commit()

        for environment, missing_name in (
            ({"STAFF_PASSWORD": "staff-test-password"}, "DEMO_CLIENT_PASSWORD"),
            ({"DEMO_CLIENT_PASSWORD": "demo-test-password"}, "STAFF_PASSWORD"),
            (
                {
                    "DEMO_CLIENT_PASSWORD": " ",
                    "STAFF_PASSWORD": "staff-test-password"
                },
                "DEMO_CLIENT_PASSWORD"
            )
        ):
            with self.subTest(missing=missing_name):
                result = self.initialize_database(environment)
                self.assertNotEqual(result.exit_code, 0)
                self.assertIn(missing_name, result.output)
                with app.app_context():
                    service = db.get_db().execute(
                        "SELECT name FROM services WHERE name = ?",
                        ("Keep Me",)
                    ).fetchone()
                self.assertIsNotNone(service)

    def test_role_constraint_and_appointment_foreign_key_are_enforced(self):
        result = self.initialize_database({
            "DEMO_CLIENT_PASSWORD": "demo-client-test-password",
            "STAFF_PASSWORD": "staff-test-password"
        })
        self.assertEqual(result.exit_code, 0, result.output)

        with app.app_context():
            connection = db.get_db()
            self.assertEqual(
                connection.execute("PRAGMA foreign_keys").fetchone()[0],
                1
            )

            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO users (username, password_hash, role) "
                    "VALUES (?, ?, ?)",
                    ("invalid_role", "hash", "customer")
                )

            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO appointments "
                    "(user_id, service_id, client_name, date, time) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (9999, 1, "Invalid User", "2027-01-15", "10:00")
                )


if __name__ == "__main__":
    unittest.main()
