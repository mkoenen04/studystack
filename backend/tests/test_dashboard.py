# *** NEW ***
# Tests for the deadline dashboard summary endpoint (MDT-37)

TODAY = "2026-12-07"


def make_course(client, headers, name):
    return client.post("/courses", json={"name": name}, headers=headers).json()


def make_assignment(client, headers, course_id, title, due, hours=1):
    return client.post(
        "/assignments",
        json={"course_id": course_id, "title": title, "due_date": due, "estimated_hours": hours},
        headers=headers,
    ).json()


def mark_done(client, headers, assignment):
    client.put(
        f"/assignments/{assignment['id']}",
        json={
            "course_id": assignment["course_id"],
            "title": assignment["title"],
            "due_date": assignment["due_date"],
            "estimated_hours": assignment["estimated_hours"],
            "is_completed": True,
        },
        headers=headers,
    )


def dashboard(client, headers, today=TODAY):
    return client.get(f"/dashboard?today={today}", headers=headers)


def test_empty_dashboard(client, auth_headers):
    response = dashboard(client, auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["today"] == TODAY
    assert body["total_assignments"] == 0
    assert body["percent_complete"] == 0
    assert body["hours_remaining"] == 0
    assert body["overdue"] == [] and body["due_this_week"] == [] and body["later"] == []
    assert body["courses"] == []


def test_assignments_are_grouped_by_due_date(client, auth_headers):
    course = make_course(client, auth_headers, "Biology")
    make_assignment(client, auth_headers, course["id"], "Late lab", "2026-12-05")
    make_assignment(client, auth_headers, course["id"], "Today quiz", "2026-12-07")
    make_assignment(client, auth_headers, course["id"], "Week end", "2026-12-13")
    make_assignment(client, auth_headers, course["id"], "Next week", "2026-12-14")

    body = dashboard(client, auth_headers).json()
    assert [a["title"] for a in body["overdue"]] == ["Late lab"]
    # Today through 6 days from now counts as this week
    assert [a["title"] for a in body["due_this_week"]] == ["Today quiz", "Week end"]
    assert [a["title"] for a in body["later"]] == ["Next week"]


def test_days_left(client, auth_headers):
    course = make_course(client, auth_headers, "Math")
    make_assignment(client, auth_headers, course["id"], "Late", "2026-12-05")
    make_assignment(client, auth_headers, course["id"], "Today", "2026-12-07")
    make_assignment(client, auth_headers, course["id"], "Soon", "2026-12-10")

    body = dashboard(client, auth_headers).json()
    assert body["overdue"][0]["days_left"] == -2
    assert [a["days_left"] for a in body["due_this_week"]] == [0, 3]


def test_completed_work_counts_toward_progress_but_leaves_the_lists(client, auth_headers):
    course = make_course(client, auth_headers, "History")
    first = make_assignment(client, auth_headers, course["id"], "Essay", "2026-12-08", hours=3)
    make_assignment(client, auth_headers, course["id"], "Reading", "2026-12-09", hours=2)
    make_assignment(client, auth_headers, course["id"], "Exam prep", "2026-12-10", hours=1.5)
    mark_done(client, auth_headers, first)

    body = dashboard(client, auth_headers).json()
    assert body["total_assignments"] == 3
    assert body["completed_assignments"] == 1
    assert body["percent_complete"] == 33
    # Only incomplete work counts as hours remaining
    assert body["hours_remaining"] == 3.5
    assert [a["title"] for a in body["due_this_week"]] == ["Reading", "Exam prep"]


def test_course_progress(client, auth_headers):
    bio = make_course(client, auth_headers, "Biology")
    chem = make_course(client, auth_headers, "Chemistry")
    make_course(client, auth_headers, "Art")
    done = make_assignment(client, auth_headers, bio["id"], "Lab 1", "2026-12-08")
    make_assignment(client, auth_headers, bio["id"], "Lab 2", "2026-12-09")
    make_assignment(client, auth_headers, chem["id"], "Problem set", "2026-12-10")
    mark_done(client, auth_headers, done)

    courses = dashboard(client, auth_headers).json()["courses"]
    # Sorted by name; a course with no assignments still appears
    assert courses == [
        {"course_id": courses[0]["course_id"], "name": "Art", "completed": 0, "total": 0},
        {"course_id": bio["id"], "name": "Biology", "completed": 1, "total": 2},
        {"course_id": chem["id"], "name": "Chemistry", "completed": 0, "total": 1},
    ]


def test_all_done_is_100_percent(client, auth_headers):
    course = make_course(client, auth_headers, "Music")
    only = make_assignment(client, auth_headers, course["id"], "Recital", "2026-12-08")
    mark_done(client, auth_headers, only)
    body = dashboard(client, auth_headers).json()
    assert body["percent_complete"] == 100
    assert body["hours_remaining"] == 0


def test_dashboard_only_shows_own_data(client, auth_headers):
    course = make_course(client, auth_headers, "Private")
    make_assignment(client, auth_headers, course["id"], "Mine", "2026-12-08")

    client.post("/auth/register", json={"email": "other@example.com", "password": "password123"})
    login = client.post("/auth/login", json={"email": "other@example.com", "password": "password123"})
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    body = dashboard(client, other_headers).json()
    assert body["total_assignments"] == 0
    assert body["courses"] == []


def test_dashboard_rejects_unreasonable_date(client, auth_headers):
    assert dashboard(client, auth_headers, today="1900-01-01").status_code == 422
    assert dashboard(client, auth_headers, today="not-a-date").status_code == 422


def test_dashboard_requires_login(client):
    assert client.get("/dashboard").status_code in (401, 403)