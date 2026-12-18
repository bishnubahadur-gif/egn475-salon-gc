import os
import sqlite3

import click
from flask import current_app, g
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.row_factory = sqlite3.Row

    return g.db


def close_db(error=None):
    db = g.pop("db", None)

    if db is not None:
        db.close()


def init_db():
    db = get_db()

    with current_app.open_resource("schema.sql") as schema_file:
        db.executescript(schema_file.read().decode("utf8"))


def seed_users_and_appointments(demo_client_password, staff_password):
    connection = get_db()
    clients = (
        (1, "maya_patel"),
        (2, "jordan_lee"),
        (3, "sofia_garcia")
    )
    for user_id, username in clients:
        connection.execute(
            "INSERT INTO users (id, username, password_hash, role) "
            "VALUES (?, ?, ?, ?)",
            (
                user_id,
                username,
                generate_password_hash(demo_client_password, method="scrypt"),
                "client"
            )
        )

    connection.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        (
            "staff",
            generate_password_hash(staff_password, method="scrypt"),
            "staff"
        )
    )
    connection.executemany(
        "INSERT INTO appointments "
        "(id, user_id, service_id, client_name, date, time, status, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            (1, 1, 1, "Maya Patel", "2026-11-18", "10:00", "pending", None),
            (2, 2, 3, "Jordan Lee", "2026-11-18", "11:30", "confirmed", None),
            (3, 3, 2, "Sofia Garcia", "2026-11-18", "14:00", "confirmed", None)
        )
    )
    connection.commit()


@click.command("init-db")
@with_appcontext
def init_db_command():
    required_passwords = {
        "DEMO_CLIENT_PASSWORD": os.environ.get("DEMO_CLIENT_PASSWORD"),
        "STAFF_PASSWORD": os.environ.get("STAFF_PASSWORD")
    }
    missing_passwords = [
        name
        for name, password in required_passwords.items()
        if not password or not password.strip()
    ]
    if missing_passwords:
        raise click.ClickException(
            "Set non-empty environment variables before initializing the database: {}.".format(
                ", ".join(missing_passwords)
            )
        )

    demo_client_password = required_passwords["DEMO_CLIENT_PASSWORD"]
    staff_password = os.environ.get("STAFF_PASSWORD")
    init_db()
    seed_users_and_appointments(demo_client_password, staff_password)
    click.echo("Initialized the database.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)