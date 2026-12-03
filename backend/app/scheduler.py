from dataclasses import dataclass
from datetime import date, time, timedelta


@dataclass(frozen=True)
class FreeSlot:
    """A stretch of time on one calendar date when the student can study."""

    day: date
    start: time
    end: time

    @property
    def minutes(self) -> int:
        start_minutes = self.start.hour * 60 + self.start.minute
        end_minutes = self.end.hour * 60 + self.end.minute
        return end_minutes - start_minutes


def compute_free_slots(blocks, start_date: date, days: int = 7) -> list[FreeSlot]:
    """Turns weekly availability blocks into free slots on real dates.

    blocks: anything with day_of_week (0 = Monday ... 6 = Sunday), start_time, end_time.
    start_date: the first day of the planning window.
    days: how many days the window covers, including start_date.

    Blocks that touch (one ends exactly when the next starts) are merged into one slot.
    The result is sorted by date and then start time.
    """
    slots: list[FreeSlot] = []

    for offset in range(days):
        current_day = start_date + timedelta(days=offset)

        # date.weekday() uses the same numbering as the database: 0 = Monday ... 6 = Sunday
        todays_blocks = sorted(
            (block for block in blocks if block.day_of_week == current_day.weekday()),
            key=lambda block: block.start_time,
        )

        for block in todays_blocks:
            previous = slots[-1] if slots else None
            if previous is not None and previous.day == current_day and previous.end == block.start_time:
                # Touching blocks form one continuous slot
                slots[-1] = FreeSlot(current_day, previous.start, block.end_time)
            else:
                slots.append(FreeSlot(current_day, block.start_time, block.end_time))

    return slots


# *** NEW *** (MDT-63)
def remove_past_time(slots: list[FreeSlot], today: date, now: time) -> list[FreeSlot]:
    """Removes free time that has already passed today.

    Slots on today that ended at or before now are dropped. A slot that is in progress starts
    at now instead, rounded up to the next 15 minutes so sessions start on a tidy time.
    Slots on other days are kept as they are.
    """
    now_minutes = now.hour * 60 + now.minute
    # Round up to the next quarter hour (09:07 becomes 09:15; 09:15 stays 09:15)
    rounded = -(-now_minutes // 15) * 15

    kept: list[FreeSlot] = []
    for slot in slots:
        if slot.day != today:
            kept.append(slot)
            continue
        end_minutes = slot.end.hour * 60 + slot.end.minute
        start_minutes = slot.start.hour * 60 + slot.start.minute
        if rounded >= end_minutes:
            # This slot is already over (or too little of it is left)
            continue
        if start_minutes < rounded:
            kept.append(FreeSlot(slot.day, time(rounded // 60, rounded % 60), slot.end))
        else:
            kept.append(slot)
    return kept


# *** NEW ***
@dataclass(frozen=True)
class StudySession:
    """One planned stretch of work on one assignment."""

    assignment_id: int
    day: date
    start: time
    end: time


# *** NEW ***
@dataclass(frozen=True)
class UnscheduledWork:
    """Time an assignment still needs that did not fit into the free slots."""

    assignment_id: int
    minutes: int


# *** NEW ***
@dataclass(frozen=True)
class ScheduleResult:
    sessions: list[StudySession]
    unscheduled: list[UnscheduledWork]


# *** NEW ***
def _to_minutes(value: time) -> int:
    return value.hour * 60 + value.minute


# *** NEW ***
def _to_time(minutes: int) -> time:
    return time(minutes // 60, minutes % 60)


# *** NEW *** (MDT-19) max_daily_minutes added; None keeps the old behaviour (no daily limit)
def build_schedule(assignments, slots, start_date: date, max_daily_minutes: int | None = None) -> ScheduleResult:
    """Plans study sessions using earliest-deadline-first.

    assignments: anything with id, due_date, and estimated_hours (only incomplete ones should be passed in).
    slots: free slots from compute_free_slots.
    start_date: the first day of the planning window. Assignments due before it are overdue.
    max_daily_minutes: the most study time to plan on any one day, or None for no limit.

    Slots are filled in time order. In each slot, the assignment with the earliest due date that
    still needs time and can still be done by its due date gets the time first. Overdue assignments
    are scheduled first and may use any slot. Once a day reaches the daily limit, the rest of that
    day's free time is left empty. Work that does not fit is returned as unscheduled.
    """
    # Minutes each assignment still needs (at least 1, so a tiny estimate is never lost)
    remaining = {
        assignment.id: max(1, round(assignment.estimated_hours * 60))
        for assignment in assignments
    }
    ordered = sorted(assignments, key=lambda assignment: (assignment.due_date, assignment.id))

    sessions: list[StudySession] = []
    # *** NEW *** (MDT-19) minutes already planned on each day, so the daily limit is shared by all of that day's slots
    planned_per_day: dict[date, int] = {}

    for slot in sorted(slots, key=lambda slot: (slot.day, slot.start)):
        cursor = _to_minutes(slot.start)
        slot_end = _to_minutes(slot.end)

        for assignment in ordered:
            if cursor >= slot_end:
                break
            if remaining[assignment.id] <= 0:
                continue

            is_overdue = assignment.due_date < start_date
            if not is_overdue and slot.day > assignment.due_date:
                # Too late for this assignment; leave the time for the next one
                continue

            # *** NEW *** (MDT-19) how much more can go on this day without passing the limit
            room = slot_end - cursor
            if max_daily_minutes is not None:
                room = min(room, max_daily_minutes - planned_per_day.get(slot.day, 0))
                if room <= 0:
                    # The day is full; skip the rest of this slot
                    break

            used = min(remaining[assignment.id], room)
            sessions.append(
                StudySession(
                    assignment_id=assignment.id,
                    day=slot.day,
                    start=_to_time(cursor),
                    end=_to_time(cursor + used),
                )
            )
            remaining[assignment.id] -= used
            cursor += used
            # *** NEW *** (MDT-19)
            planned_per_day[slot.day] = planned_per_day.get(slot.day, 0) + used

    unscheduled = [
        UnscheduledWork(assignment_id=assignment.id, minutes=remaining[assignment.id])
        for assignment in ordered
        if remaining[assignment.id] > 0
    ]
    return ScheduleResult(sessions=sessions, unscheduled=unscheduled)