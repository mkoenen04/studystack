# *** NEW ***
# Tests for availability blocks and the GET /schedule endpoint

# 2026-12-07 is a Monday; day_of_week 0 = Monday
MONDAY = "2026-12-07"


def add_block(client, headers, day, start, end):
    return client.post(
        "/availability",
        json={"day_of_week": day, "start_time": start, "end_time": end},
        headers=headers,
    )


def test_create_and_list_availability(client, auth_headers):
    response = add_block(client, auth_headers, 0, "09:00", "11:00")
    assert response.status_code == 201

    blocks = client.get("/availability", headers=auth_headers).json()
    assert len(blocks) == 1
    assert blocks[0]["day_of_week"] == 0


def test_end_time_must_be_after_start(client, auth_headers):
    response = add_block(client, auth_headers, 0, "11:00", "09:00")
    assert response.status_code == 422


def test_overlapping_blocks_are_rejected(client, auth_headers):
    add_block(client, auth_headers, 0, "09:00", "11:00")
    response = add_block(client, auth_headers, 0, "10:00", "12:00")
    assert response.status_code == 409


def test_touching_blocks_are_allowed(client, auth_headers):
    add_block(client, auth_headers, 0, "09:00", "11:00")
    response = add_block(client, auth_headers, 0, "11:00", "12:00")
    assert response.status_code == 201


def test_delete_availability_block(client, auth_headers):
    block = add_block(client, auth_headers, 2, "18:00", "20:00").json()
    response = client.delete(f"/availability/{block['id']}", headers=auth_headers)
    assert response.status_code == 204
    assert client.get("/availability", headers=auth_headers).json() == []


def test_delete_missing_block_returns_404(client, auth_headers):
    response = client.delete("/availability/999", headers=auth_headers)
    assert response.status_code == 404


def test_empty_schedule(client, auth_headers):
    response = client.get(f"/schedule?start={MONDAY}", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["sessions"] == []
    assert body["unscheduled"] == []


def test_schedule_places_assignment_in_free_time(client, auth_headers):
    add_block(client, auth_headers, 0, "09:00", "12:00")
    course = client.post("/courses", json={"name": "Writing"}, headers=auth_headers).json()
    client.post(
        "/assignments",
        json={"course_id": course["id"], "title": "Essay", "due_date": "2026-12-10", "estimated_hours": 2},
        headers=auth_headers,
    )

    body = client.get(f"/schedule?start={MONDAY}", headers=auth_headers).json()
    assert body["scheduled_hours"] == 2
    assert body["sessions"][0]["title"] == "Essay"
    assert body["sessions"][0]["day"] == MONDAY
    assert body["unscheduled"] == []


def test_schedule_reports_work_that_does_not_fit(client, auth_headers):
    add_block(client, auth_headers, 0, "09:00", "10:00")
    course = client.post("/courses", json={"name": "Chemistry"}, headers=auth_headers).json()
    client.post(
        "/assignments",
        json={"course_id": course["id"], "title": "Big Project", "due_date": "2026-12-10", "estimated_hours": 5},
        headers=auth_headers,
    )

    body = client.get(f"/schedule?start={MONDAY}", headers=auth_headers).json()
    assert len(body["unscheduled"]) == 1
    assert body["unscheduled"][0]["title"] == "Big Project"


def test_schedule_rejects_unreasonable_start_date(client, auth_headers):
    response = client.get("/schedule?start=1900-01-01", headers=auth_headers)
    assert response.status_code == 422