# *** NEW ***
# Tests for editing, completing, and deleting assignments (MDT-24)

# 2026-12-07 is a Monday; day_of_week 0 = Monday
MONDAY = "2026-12-07"


def register_and_login(client, email):
    # Helper for tests that need a second user
    client.post("/auth/register", json={"email": email, "password": "password123"})
    response = client.post("/auth/login", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_course(client, headers, name):
    return client.post("/courses", json={"name": name}, headers=headers).json()


def make_assignment(client, headers, course_id, title="Essay", due="2026-12-10", hours=2):
    return client.post(
        "/assignments",
        json={"course_id": course_id, "title": title, "due_date": due, "estimated_hours": hours},
        headers=headers,
    ).json()


def full_update(assignment, **changes):
    # PUT sends every editable field; start from the current values and apply the changes
    body = {
        "course_id": assignment["course_id"],
        "title": assignment["title"],
        "due_date": assignment["due_date"],
        "estimated_hours": assignment["estimated_hours"],
        "is_completed": assignment["is_completed"],
    }
    body.update(changes)
    return body


def test_edit_assignment(client, auth_headers):
    course = make_course(client, auth_headers, "Writing")
    assignment = make_assignment(client, auth_headers, course["id"])

    response = client.put(
        f"/assignments/{assignment['id']}",
        json=full_update(assignment, title="Final essay", due_date="2026-12-12", estimated_hours=4),
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Final essay"
    assert body["due_date"] == "2026-12-12"
    assert body["estimated_hours"] == 4

    # The change is saved, not just returned
    saved = client.get("/assignments", headers=auth_headers).json()[0]
    assert saved["title"] == "Final essay"


def test_move_assignment_to_another_course(client, auth_headers):
    first = make_course(client, auth_headers, "Biology")
    second = make_course(client, auth_headers, "Chemistry")
    assignment = make_assignment(client, auth_headers, first["id"])

    response = client.put(
        f"/assignments/{assignment['id']}",
        json=full_update(assignment, course_id=second["id"]),
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["course_id"] == second["id"]


def test_mark_complete_and_back(client, auth_headers):
    course = make_course(client, auth_headers, "Math")
    assignment = make_assignment(client, auth_headers, course["id"])

    done = client.put(
        f"/assignments/{assignment['id']}",
        json=full_update(assignment, is_completed=True),
        headers=auth_headers,
    )
    assert done.json()["is_completed"] is True

    undone = client.put(
        f"/assignments/{assignment['id']}",
        json=full_update(done.json(), is_completed=False),
        headers=auth_headers,
    )
    assert undone.json()["is_completed"] is False


def test_completed_assignment_leaves_the_schedule(client, auth_headers):
    client.post(
        "/availability",
        json={"day_of_week": 0, "start_time": "09:00", "end_time": "12:00"},
        headers=auth_headers,
    )
    course = make_course(client, auth_headers, "History")
    assignment = make_assignment(client, auth_headers, course["id"])
    assert len(client.get(f"/schedule?start={MONDAY}", headers=auth_headers).json()["sessions"]) == 1

    client.put(
        f"/assignments/{assignment['id']}",
        json=full_update(assignment, is_completed=True),
        headers=auth_headers,
    )
    body = client.get(f"/schedule?start={MONDAY}", headers=auth_headers).json()
    assert body["sessions"] == []
    assert body["unscheduled"] == []


def test_edit_validation(client, auth_headers):
    course = make_course(client, auth_headers, "Physics")
    assignment = make_assignment(client, auth_headers, course["id"])

    for bad_change in [{"title": ""}, {"estimated_hours": 0}, {"estimated_hours": 101}, {"due_date": "not-a-date"}]:
        response = client.put(
            f"/assignments/{assignment['id']}",
            json=full_update(assignment, **bad_change),
            headers=auth_headers,
        )
        assert response.status_code == 422, bad_change


def test_edit_missing_assignment_returns_404(client, auth_headers):
    course = make_course(client, auth_headers, "Art")
    response = client.put(
        "/assignments/999",
        json={"course_id": course["id"], "title": "Ghost", "due_date": "2026-12-10",
              "estimated_hours": 1, "is_completed": False},
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_cannot_move_assignment_to_another_users_course(client, auth_headers):
    course = make_course(client, auth_headers, "Mine")
    assignment = make_assignment(client, auth_headers, course["id"])
    other_headers = register_and_login(client, "other@example.com")
    other_course = make_course(client, other_headers, "Theirs")

    response = client.put(
        f"/assignments/{assignment['id']}",
        json=full_update(assignment, course_id=other_course["id"]),
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_cannot_edit_or_delete_another_users_assignment(client, auth_headers):
    course = make_course(client, auth_headers, "Private")
    assignment = make_assignment(client, auth_headers, course["id"])
    other_headers = register_and_login(client, "other@example.com")
    other_course = make_course(client, other_headers, "Other")

    edit = client.put(
        f"/assignments/{assignment['id']}",
        json=full_update(assignment, course_id=other_course["id"], title="Hacked"),
        headers=other_headers,
    )
    assert edit.status_code == 404

    delete = client.delete(f"/assignments/{assignment['id']}", headers=other_headers)
    assert delete.status_code == 404

    # The owner's assignment is untouched
    assert client.get("/assignments", headers=auth_headers).json()[0]["title"] == "Essay"


def test_delete_assignment(client, auth_headers):
    course = make_course(client, auth_headers, "Music")
    assignment = make_assignment(client, auth_headers, course["id"])

    response = client.delete(f"/assignments/{assignment['id']}", headers=auth_headers)
    assert response.status_code == 204
    assert client.get("/assignments", headers=auth_headers).json() == []


def test_delete_missing_assignment_returns_404(client, auth_headers):
    response = client.delete("/assignments/999", headers=auth_headers)
    assert response.status_code == 404


def test_edit_and_delete_require_login(client):
    assert client.delete("/assignments/1").status_code in (401, 403)
    assert client.put("/assignments/1", json={}).status_code in (401, 403)