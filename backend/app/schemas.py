# *** NEW ***
from datetime import date, datetime, time

from pydantic import BaseModel, EmailStr, Field, model_validator


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class UserResponse(BaseModel):
    # The response never includes the password or its hash
    id: int
    email: EmailStr
    created_at: datetime

    model_config = {"from_attributes": True}


# *** NEW *** (MDT-17)
class SettingsUpdate(BaseModel):
    # None (or leaving it out) removes the limit; otherwise more than 0 and at most 24 hours
    max_daily_hours: float | None = Field(default=None, gt=0, le=24)


# *** NEW *** (MDT-17)
class SettingsResponse(BaseModel):
    max_daily_hours: float | None

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CourseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    # Trims spaces so "  Math  " and "Math" are the same course
    model_config = {"str_strip_whitespace": True}


class CourseResponse(BaseModel):
    id: int
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AssignmentCreate(BaseModel):
    course_id: int
    title: str = Field(min_length=1, max_length=200)
    due_date: date
    estimated_hours: float = Field(gt=0, le=100)

    model_config = {"str_strip_whitespace": True}


# *** NEW ***
class AssignmentUpdate(BaseModel):
    # PUT replaces every editable field, so the page always sends the whole assignment
    course_id: int
    title: str = Field(min_length=1, max_length=200)
    due_date: date
    estimated_hours: float = Field(gt=0, le=100)
    is_completed: bool

    model_config = {"str_strip_whitespace": True}


class AssignmentResponse(BaseModel):
    id: int
    course_id: int
    title: str
    due_date: date
    estimated_hours: float
    is_completed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# *** NEW ***
class AvailabilityCreate(BaseModel):
    day_of_week: int = Field(ge=0, le=6)
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def end_must_be_after_start(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time.")
        return self


# *** NEW ***
class AvailabilityResponse(BaseModel):
    id: int
    day_of_week: int
    start_time: time
    end_time: time

    model_config = {"from_attributes": True}

# *** NEW ***
class ScheduleSessionResponse(BaseModel):
    assignment_id: int
    title: str
    course_name: str
    due_date: date
    is_overdue: bool
    day: date
    start_time: time
    end_time: time


# *** NEW ***
class UnscheduledWorkResponse(BaseModel):
    assignment_id: int
    title: str
    course_name: str
    due_date: date
    is_overdue: bool
    hours_short: float


# *** NEW ***
# *** NEW *** (MDT-37) one incomplete assignment as shown on the dashboard
class DashboardAssignment(BaseModel):
    id: int
    title: str
    course_name: str
    due_date: date
    estimated_hours: float
    # Negative when overdue, 0 when due today
    days_left: int


# *** NEW *** (MDT-37) progress for one course
class DashboardCourse(BaseModel):
    course_id: int
    name: str
    completed: int
    total: int


# *** NEW *** (MDT-37)
class DashboardResponse(BaseModel):
    today: date
    total_assignments: int
    completed_assignments: int
    percent_complete: int
    hours_remaining: float
    overdue: list[DashboardAssignment]
    due_this_week: list[DashboardAssignment]
    later: list[DashboardAssignment]
    courses: list[DashboardCourse]


class ScheduleResponse(BaseModel):
    start_date: date
    end_date: date
    scheduled_hours: float
    # *** NEW *** (MDT-19) the daily limit used for this plan, or None when there is no limit
    max_daily_hours: float | None = None
    sessions: list[ScheduleSessionResponse]
    unscheduled: list[UnscheduledWorkResponse]