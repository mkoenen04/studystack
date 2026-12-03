# *** NEW ***
# Tests for skipping free time that has already passed today (MDT-63)
from datetime import date, time

from app.scheduler import FreeSlot, remove_past_time

MONDAY = date(2026, 12, 7)
TUESDAY = date(2026, 12, 8)


def test_finished_slots_today_are_dropped():
    slots = [FreeSlot(MONDAY, time(9, 0), time(11, 0)), FreeSlot(MONDAY, time(18, 0), time(20, 0))]
    assert remove_past_time(slots, MONDAY, time(12, 0)) == [FreeSlot(MONDAY, time(18, 0), time(20, 0))]


def test_slot_in_progress_starts_at_the_next_quarter_hour():
    slots = [FreeSlot(MONDAY, time(9, 0), time(12, 0))]
    assert remove_past_time(slots, MONDAY, time(10, 7)) == [FreeSlot(MONDAY, time(10, 15), time(12, 0))]


def test_exact_quarter_hour_is_kept():
    slots = [FreeSlot(MONDAY, time(9, 0), time(12, 0))]
    assert remove_past_time(slots, MONDAY, time(10, 15)) == [FreeSlot(MONDAY, time(10, 15), time(12, 0))]


def test_slot_with_less_than_a_quarter_hour_left_is_dropped():
    slots = [FreeSlot(MONDAY, time(9, 0), time(10, 10))]
    assert remove_past_time(slots, MONDAY, time(10, 5)) == []


def test_future_slots_today_and_other_days_are_untouched():
    slots = [FreeSlot(MONDAY, time(15, 0), time(17, 0)), FreeSlot(TUESDAY, time(8, 0), time(9, 0))]
    assert remove_past_time(slots, MONDAY, time(13, 0)) == slots


def test_schedule_endpoint_skips_past_time_today(client, auth_headers):
    client.post(
        "/availability",
        json={"day_of_week": 0, "start_time": "09:00", "end_time": "12:00"},
        headers=auth_headers,
    )
    course = client.post("/courses", json={"name": "Writing"}, headers=auth_headers).json()
    client.post(
        "/assignments",
        json={"course_id": course["id"], "title": "Essay", "due_date": "2026-12-12", "estimated_hours": 2},
        headers=auth_headers,
    )

    # Without "now", the whole morning is used (old behaviour)
    morning = client.get("/schedule?start=2026-12-07", headers=auth_headers).json()
    assert morning["sessions"][0]["start_time"] == "09:00:00"

    # At 10:40 on Monday, the plan can only start at 10:45
    late = client.get("/schedule?start=2026-12-07&now=10:40", headers=auth_headers).json()
    assert late["sessions"][0]["day"] == "2026-12-07"
    assert late["sessions"][0]["start_time"] == "10:45:00"
    assert late["scheduled_hours"] == 1.25


def test_schedule_rejects_bad_time(client, auth_headers):
    assert client.get("/schedule?start=2026-12-07&now=25:00", headers=auth_headers).status_code == 422