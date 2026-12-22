import db


def test_whitespace_only_registration_password_is_rejected_without_saving_user(
    app,
    client
):
    username = "spaces_only"
    response = client.post(
        "/register",
        data={"username": username, "password": " " * 8}
    )

    with app.app_context():
        saved_count = db.get_db().execute(
            "SELECT COUNT(*) FROM users WHERE username = ?",
            (username,)
        ).fetchone()[0]

    assert response.status_code == 400 and saved_count == 0, (
        "Expected HTTP 400 with no saved user; got HTTP {} and {} saved."
        .format(response.status_code, saved_count)
    )
    assert b'role="alert"' in response.data
    assert b"Password cannot consist only of whitespace." in response.data


def test_registration_preserves_spaces_in_valid_password(app, client):
    password = " pass word "
    response = client.post(
        "/register",
        data={"username": "spaced_password", "password": password}
    )

    assert response.status_code == 302

    login_response = client.post(
        "/login",
        data={"username": "spaced_password", "password": password}
    )
    assert login_response.status_code == 302

    trimmed_password_response = client.post(
        "/login",
        data={"username": "spaced_password", "password": password.strip()}
    )
    assert trimmed_password_response.status_code == 401
    assert b"Incorrect username or password" in trimmed_password_response.data
