import db
import pytest


@pytest.mark.parametrize(
    ("path", "category"),
    (
        ("/admin/services/new", ""),
        ("/admin/services/new", "   "),
        ("/services/1/edit", ""),
        ("/services/1/edit", "   ")
    )
)
def test_blank_category_is_rejected_without_saving_or_updating(
    app,
    client,
    login,
    path,
    category
):
    login("test_staff", "test-staff-password")
    service_name = "Blank Category Probe"
    with app.app_context():
        original = dict(db.get_db().execute(
            "SELECT category FROM services WHERE id = ?",
            (1,)
        ).fetchone())
        original_count = db.get_db().execute(
            "SELECT COUNT(*) FROM services"
        ).fetchone()[0]

    if path == "/services/1/edit":
        service_name = "Haircut"
    response = client.post(
        path,
        data={
            "name": service_name,
            "category": category,
            "duration_minutes": "30",
            "price": "25.00"
        }
    )

    with app.app_context():
        connection = db.get_db()
        current_category = connection.execute(
            "SELECT category FROM services WHERE id = ?",
            (1,)
        ).fetchone()["category"]
        current_count = connection.execute(
            "SELECT COUNT(*) FROM services"
        ).fetchone()[0]

    unchanged = (
        current_category == original["category"]
        and current_count == original_count
    )
    assert response.status_code == 400 and unchanged, (
        "Expected HTTP 400 with service data unchanged; got HTTP {}, "
        "category={!r}, count={} (before {})."
        .format(
            response.status_code,
            current_category,
            current_count,
            original_count
        )
    )
    assert b'role="alert"' in response.data
    assert b"Service category is required." in response.data
