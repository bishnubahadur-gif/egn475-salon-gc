import db
import pytest


@pytest.mark.parametrize(
    ("path", "service_name", "price", "expected_error"),
    (
        (
            "/admin/services/new",
            "Extreme Price New Service",
            "9" * 500,
            b"Price exceeds the maximum supported amount."
        ),
        (
            "/services/1/edit",
            None,
            "9" * 500,
            b"Price exceeds the maximum supported amount."
        ),
        (
            "/admin/services/new",
            "Non-finite Price New Service",
            "Infinity",
            b"Price must be a valid amount greater than $0.00."
        ),
        (
            "/services/1/edit",
            None,
            "NaN",
            b"Price must be a valid amount greater than $0.00."
        )
    )
)
def test_extreme_service_price_is_rejected_without_saving_or_updating(
    app,
    client,
    login,
    monkeypatch,
    path,
    service_name,
    price,
    expected_error
):
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    login("test_staff", "test-staff-password")
    if service_name is None:
        with app.app_context():
            original = dict(db.get_db().execute(
                "SELECT name, category, duration_minutes, price_cents "
                "FROM services WHERE id = ?",
                (1,)
            ).fetchone())
        service_name = original["name"]
        category = original["category"]
        duration = str(original["duration_minutes"])
    else:
        category = "Test"
        duration = "30"

    response = client.post(
        path,
        data={
            "name": service_name,
            "category": category,
            "duration_minutes": duration,
            "price": price
        }
    )

    with app.app_context():
        connection = db.get_db()
        if path == "/admin/services/new":
            saved_count = connection.execute(
                "SELECT COUNT(*) FROM services WHERE name = ?",
                (service_name,)
            ).fetchone()[0]
            unchanged = saved_count == 0
        else:
            saved = dict(connection.execute(
                "SELECT name, category, duration_minutes, price_cents "
                "FROM services WHERE id = ?",
                (1,)
            ).fetchone())
            unchanged = saved == original

    assert response.status_code == 400 and unchanged, (
        "Expected HTTP 400 with service data unchanged; got HTTP {} "
        "and unchanged={!r}."
        .format(response.status_code, unchanged)
    )
    assert b'role="alert"' in response.data
    assert expected_error in response.data


@pytest.mark.parametrize(
    ("path", "service_name"),
    (
        ("/admin/services/new", "Valid Price New Service"),
        ("/services/1/edit", "Haircut")
    )
)
def test_normal_service_price_remains_supported(
    app,
    client,
    login,
    path,
    service_name
):
    login("test_staff", "test-staff-password")
    response = client.post(
        path,
        data={
            "name": service_name,
            "category": "Test",
            "duration_minutes": "30",
            "price": "45.67"
        }
    )

    with app.app_context():
        saved_price = db.get_db().execute(
            "SELECT price_cents FROM services WHERE name = ?",
            (service_name,)
        ).fetchone()["price_cents"]

    assert response.status_code == 302
    assert saved_price == 4567
