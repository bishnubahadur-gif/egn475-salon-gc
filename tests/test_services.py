import os
import tempfile
import unittest

import db
from app import app


class ServicesTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "salon.sqlite")
        self.original_database = app.config["DATABASE"]
        app.config["DATABASE"] = self.database_path
        with app.app_context():
            db.init_db()
            db.seed_users_and_appointments(
                "services-demo-password",
                "services-staff-password"
            )
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = 4

    def tearDown(self):
        with app.app_context():
            db.close_db()
        app.config["DATABASE"] = self.original_database
        self.temp_dir.cleanup()

    def test_search_matches_service_names_case_insensitively(self):
        response = self.client.get("/services?search=hAiR%20cOlOrInG")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Hair Coloring", response.data)
        self.assertNotIn(b"Haircut", response.data)

    def test_search_matches_categories_and_can_be_cleared(self):
        response = self.client.get("/services?search=sTyLiNg")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Hair Styling", response.data)
        self.assertIn(b"Blow Dry", response.data)
        self.assertNotIn(b"Hair Coloring", response.data)
        self.assertIn(b'href="/services" role="button" class="secondary"', response.data)

    def test_no_matches_show_helpful_message(self):
        response = self.client.get("/services?search=not-a-service")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No services match", response.data)
        self.assertIn(b"Try another name or category", response.data)
        self.assertNotIn(b"Haircut", response.data)

    def test_search_results_keep_existing_service_actions(self):
        response = self.client.get("/services?search=haircut")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'href="/services/1"', response.data)
        self.assertIn(b'href="/services/1/edit"', response.data)
        self.assertIn(b'action="/services/1/delete"', response.data)

    def test_details_edit_and_delete_actions_still_work(self):
        self.assertEqual(self.client.get("/services/1").status_code, 200)
        self.assertEqual(self.client.get("/services/1/edit").status_code, 200)
        self.assertEqual(self.client.get("/admin/services/new").status_code, 200)

        create_response = self.client.post(
            "/admin/services/new",
            data={
                "name": "Scalp Massage",
                "category": "Treatment",
                "duration_minutes": "30",
                "price": "25.00"
            }
        )
        self.assertEqual(create_response.status_code, 302)
        with app.app_context():
            created = db.get_db().execute(
                "SELECT id FROM services WHERE name = ?",
                ("Scalp Massage",)
            ).fetchone()
        self.assertIsNotNone(created)

        response = self.client.post("/services/6/delete")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/services")
        with app.app_context():
            service = db.get_db().execute(
                "SELECT id FROM services WHERE id = ?",
                (6,)
            ).fetchone()
        self.assertIsNone(service)


if __name__ == "__main__":
    unittest.main()
