import os

import pytest
from werkzeug.security import generate_password_hash

import db
from app import app as salon_app


TEST_CLIENT_USERNAME = "test_client"
TEST_CLIENT_PASSWORD = "test-client-password"
TEST_STAFF_USERNAME = "test_staff"
TEST_STAFF_PASSWORD = "test-staff-password"


@pytest.fixture
def app(tmp_path):
    original_database = salon_app.config["DATABASE"]
    original_testing = salon_app.config.get("TESTING")
    salon_app.config.update(
        DATABASE=os.fspath(tmp_path / "salon.sqlite"),
        TESTING=True
    )

    try:
        with salon_app.app_context():
            db.init_db()
            connection = db.get_db()
            connection.executemany(
                "INSERT INTO users (username, password_hash, role) "
                "VALUES (?, ?, ?)",
                (
                    (
                        TEST_CLIENT_USERNAME,
                        generate_password_hash(
                            TEST_CLIENT_PASSWORD,
                            method="scrypt"
                        ),
                        "client"
                    ),
                    (
                        TEST_STAFF_USERNAME,
                        generate_password_hash(
                            TEST_STAFF_PASSWORD,
                            method="scrypt"
                        ),
                        "staff"
                    )
                )
            )
            connection.commit()

        yield salon_app
    finally:
        with salon_app.app_context():
            db.close_db()
        salon_app.config["DATABASE"] = original_database
        if original_testing is None:
            salon_app.config.pop("TESTING", None)
        else:
            salon_app.config["TESTING"] = original_testing


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(client):
    def login_user(
        username=TEST_CLIENT_USERNAME,
        password=TEST_CLIENT_PASSWORD
    ):
        return client.post(
            "/login",
            data={"username": username, "password": password}
        )

    return login_user
