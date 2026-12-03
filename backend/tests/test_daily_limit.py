# *** NEW ***
# Tests for the daily study limit setting (MDT-17) and the scheduler cap (MDT-19)
from datetime import date, time
from types import SimpleNamespace

from app.scheduler import FreeSlot, build_schedule

# 2026-12-07 is a Monday; day_of_week 0 = Monday
MONDAY = date(2026, 12, 7)
TUESDAY = date(2026, 12, 8)


def assignment(id, due, hours):
    return SimpleNamespace(id=id, due_date=due, estimated_hours=hours)


def minutes_on(sessions, day):
    total = 0
    for session in sessions:
        if session.day == day:
            total += (session.end.hour * 60 + session.end.minute) - (session.start.hour * 60 + session.start.minute)
    return total


# ----- Scheduler (unit tests) -----

def test_no_limit_keeps_old_behaviour():
    slots = [FreeSlot(MONDAY, time(9, 0), time(14, 0))]
    result = build_schedule([assignment(1, date(2026, 12, 10), 4)], slots, MONDAY)
    assert minutes_on(result.sessions, MONDAY) == 240
    assert result.unscheduled == []


def test_limit_caps_a_single_slot():
    slots = [FreeSlot(MONDAY, time(9, 0), time(14, 0))]
    result = build_schedule([assignment(1, date(2026, 12, 10), 4)], slots, MONDAY, max_daily_minutes=120)
    assert minutes_on(result.sessions, MONDAY) == 120
    assert result.sessions[0].start == time(9, 0)
    assert result.sessions[0].end == time(11, 0)
    # The other 2 hours don't fit this week
    assert result.unscheduled[0].minutes == 120


def test_limit_is_shared_by_all_slots_on_the_same_day():
    slots = [
        FreeSlot(MONDAY, time(9, 0), time(10, 0)),
        FreeSlot(MONDAY, time(13, 0), time(15, 0)),
    ]
    result = build_schedule([assignment(1, date(2026, 12, 10), 3)], slots, MONDAY, max_daily_minutes=90)
    assert minutes_on(result.sessions, MONDAY) == 90
    # 60 minutes in the morning, 30 in the afternoon, then the day is full
    assert [(s.start, s.end) for s in result.sessions] == [
        (time(9, 0), time(10, 0)),
        (time(13, 0), time(13, 30)),
    ]


def test_limit_pushes_work_to_the_next_day():
    slots = [
        FreeSlot(MONDAY, time(9, 0), time(13, 0)),
        FreeSlot(TUESDAY, time(9, 0), time(13, 0)),
    ]
    result = build_schedule([assignment(1, date(2026, 12, 10), 3)], slots, MONDAY, max_daily_minutes=120)
    assert minutes_on(result.sessions, MONDAY) == 120
    assert minutes_on(result.sessions, TUESDAY) == 60
    assert result.unscheduled == []


def test_limit_covers_several_assignments_together():
    slots = [FreeSlot(MONDAY, time(9, 0), time(17, 0))]
    work = [assignment(1, date(2026, 12, 9), 1), assignment(2, date(2026, 12, 10), 2)]
    result = build_schedule(work, slots, MONDAY, max_daily_minutes=120)
    # Earliest deadline first: 1 h of assignment 1, then only 1 h of assignment 2 fits
    assert minutes_on(result.sessions, MONDAY) == 120
    assert result.sessions[0].assignment_id == 1
    assert result.sessions[1].assignment_id == 2
    assert result.unscheduled[0].assignment_id == 2
    assert result.unscheduled[0].minutes == 60


# ----- Settings endpoints -----

def test_new_user_has_no_limit(client, auth_headers):
    response = client.get("/users/me/settings", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == {"max_daily_hours": None}


def test_set_and_read_limit(client, auth_headers):
    response = client.put("/users/me/settings", json={"max_daily_hours": 3}, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["max_daily_hours"] == 3
    assert client.get("/users/me/settings", headers=auth_headers).json()["max_daily_hours"] == 3


def test_remove_limit(client, auth_headers):
    client.put("/users/me/settings", json={"max_daily_hours": 3}, headers=auth_headers)
    response = client.put("/users/me/settings", json={"max_daily_hours": None}, headers=auth_headers)
    assert response.json()["max_daily_hours"] is None


def test_limit_validation(client, auth_headers):
    for bad in [0, -1, 25, "lots"]:
        response = client.put("/users/me/settings", json={"max_daily_hours": bad}, headers=auth_headers)
        assert response.status_code == 422, bad


def test_settings_are_per_user(client, auth_headers):
    client.put("/users/me/settings", json={"max_daily_hours": 2}, headers=auth_headers)
    client.post("/auth/register", json={"email": "other@example.com", "password": "password123"})
    login = client.post("/auth/login", json={"email": "other@example.com", "password": "password123"})
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/users/me/settings", headers=other_headers).json()["max_daily_hours"] is None


def test_settings_require_login(client):
    assert client.get("/users/me/settings").status_code in (401, 403)
    assert client.put("/users/me/settings", json={"max_daily_hours": 2}).status_code in (401, 403)


# ----- The /schedule endpoint uses the limit -----

def test_schedule_endpoint_respects_limit(client, auth_headers):
    client.post(
        "/availability",
        json={"day_of_week": 0, "start_time": "09:00", "end_time": "17:00"},
        headers=auth_headers,
    )
    course = client.post("/courses", json={"name": "Writing"}, headers=auth_headers).json()
    client.post(
        "/assignments",
        json={"course_id": course["id"], "title": "Essay", "due_date": "2026-12-12", "estimated_hours": 5},
        headers=auth_headers,
    )

    no_limit = client.get("/schedule?start=2026-12-07", headers=auth_headers).json()
    assert no_limit["scheduled_hours"] == 5
    assert no_limit["max_daily_hours"] is None

    client.put("/users/me/settings", json={"max_daily_hours": 2}, headers=auth_headers)
    limited = client.get("/schedule?start=2026-12-07", headers=auth_headers).json()
    assert limited["scheduled_hours"] == 2
    assert limited["max_daily_hours"] == 2
    assert limited["unscheduled"][0]["hours_short"] == 3