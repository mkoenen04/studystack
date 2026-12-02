# *** NEW ***
# Tests for creating and listing courses and assignments


def register_and_login(client, email):
    # Helper for tests that need a second user
    client.post("/auth/register", json={"email": email, "password": "password123"})
    response = client.post("/auth/login", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_create_and_list_course(client, auth_headers):
    response = client.post("/courses", json={"name": "Modern Technologies"}, headers=auth_headers)
    assert response.status_code == 201
    assert response.json()["name"] == "Modern Technologies"

    courses = client.get("/courses", headers=auth_headers).json()
    assert [course["name"] for course in courses] == ["Modern Technologies"]


def test_duplicate_course_name_is_rejected(client, auth_headers):
    client.post("/courses", json={"name": "Statistics"}, headers=auth_headers)
    response = client.post("/courses", json={"name": "statistics"}, headers=auth_headers)
    assert response.status_code == 409


def test_users_only_see_their_own_courses(client, auth_headers):
    client.post("/courses", json={"name": "My Course"}, headers=auth_headers)
    other_headers = register_and_login(client, "other@example.com")
    assert client.get("/courses", headers=other_headers).json() == []


def test_create_assignment(client, auth_headers):
    course = client.post("/courses", json={"name": "Databases"}, headers=auth_headers).json()
    response = client.post(
        "/assignments",
        json={"course_id": course["id"], "title": "ER Diagram", "due_date": "2026-12-10", "estimated_hours": 3},
        headers=auth_headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "ER Diagram"
    assert body["is_completed"] is False


def test_assignments_are_listed_by_due_date(client, auth_headers):
    course = client.post("/courses", json={"name": "Algorithms"}, headers=auth_headers).json()
    for title, due in [("Later", "2026-12-20"), ("Sooner", "2026-12-05")]:
        client.post(
            "/assignments",
            json={"course_id": course["id"], "title": title, "due_date": due, "estimated_hours": 2},
            headers=auth_headers,
        )
    assignments = client.get("/assignments", headers=auth_headers).json()
    assert [a["title"] for a in assignments] == ["Sooner", "Later"]


def test_assignment_for_missing_course_is_rejected(client, auth_headers):
    response = client.post(
        "/assignments",
        json={"course_id": 999, "title": "Ghost", "due_date": "2026-12-10", "estimated_hours": 1},
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_cannot_add_assignment_to_another_users_course(client, auth_headers):
    course = client.post("/courses", json={"name": "Private"}, headers=auth_headers).json()
    other_headers = register_and_login(client, "other@example.com")
    response = client.post(
        "/assignments",
        json={"course_id": course["id"], "title": "Sneaky", "due_date": "2026-12-10", "estimated_hours": 1},
        headers=other_headers,
    )
    assert response.status_code == 404


def test_estimated_hours_must_be_positive(client, auth_headers):
    course = client.post("/courses", json={"name": "Physics"}, headers=auth_headers).json()
    response = client.post(
        "/assignments",
        json={"course_id": course["id"], "title": "Lab", "due_date": "2026-12-10", "estimated_hours": 0},
        headers=auth_headers,
    )
    assert response.status_code == 422