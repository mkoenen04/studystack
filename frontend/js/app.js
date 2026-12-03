// Address of the backend API as seen from the browser
const API_URL = window.STUDYSTACK_API_URL || "http://localhost:8080";
const TOKEN_KEY = "studystack_token";

// Day numbers match the backend: 0 = Monday ... 6 = Sunday
const DAY_NAMES = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

// ----- Small helpers -----
function setMessage(element, text, isError) {
  // textContent (not innerHTML) so server text can never inject HTML
  element.textContent = text;
  // *** NEW *** (MDT-63) colours come from the stylesheet (.message.success / .message.error)
  element.classList.add("message");
  element.classList.toggle("error", Boolean(isError));
  element.classList.toggle("success", !isError && text !== "");
}

function saveToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

// *** NEW ***
// Date helpers. Dates are handled as "YYYY-MM-DD" text and built from their parts,
// so the browser's time zone can never shift a date by a day.
function toIsoDate(dateObject) {
  const month = String(dateObject.getMonth() + 1).padStart(2, "0");
  const day = String(dateObject.getDate()).padStart(2, "0");
  return dateObject.getFullYear() + "-" + month + "-" + day;
}

// *** NEW ***
function parseIsoDate(text) {
  const parts = text.split("-");
  return new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
}

// *** NEW *** (MDT-63) "2026-12-03" becomes "Thu, Dec 3" for display (the API still uses ISO dates)
function formatFriendlyDate(isoDate) {
  return parseIsoDate(isoDate).toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
  });
}

// *** NEW ***
function addDaysIso(isoDate, offset) {
  const dateObject = parseIsoDate(isoDate);
  dateObject.setDate(dateObject.getDate() + offset);
  return toIsoDate(dateObject);
}

// *** NEW ***
function formatDayLabel(isoDate) {
  // Example: "Mon 11/23". JavaScript's getDay() starts on Sunday, so shift it to start on Monday.
  const dateObject = parseIsoDate(isoDate);
  const dayIndex = (dateObject.getDay() + 6) % 7;
  return DAY_NAMES[dayIndex].slice(0, 3) + " " + (dateObject.getMonth() + 1) + "/" + dateObject.getDate();
}

// Course names by id, so the assignment list can show names instead of numbers
let coursesById = {};

async function authFetch(path, options) {
  // Sends a request with the saved token; logs the user out if the token is rejected
  const settings = options || {};
  const headers = Object.assign({}, settings.headers, {
    Authorization: "Bearer " + getToken(),
  });
  const response = await fetch(API_URL + path, Object.assign({}, settings, { headers: headers }));
  if (response.status === 401) {
    clearToken();
    showLoggedOutView();
  }
  return response;
}

async function loadCourses() {
  const select = document.getElementById("assignment-course");
  select.replaceChildren();
  coursesById = {};

  try {
    const response = await authFetch("/courses");
    if (!response.ok) {
      return;
    }
    const courses = await response.json();

    if (courses.length === 0) {
      const placeholder = document.createElement("option");
      placeholder.value = "";
      placeholder.textContent = "Add a course first";
      select.appendChild(placeholder);
      return;
    }

    for (const course of courses) {
      coursesById[course.id] = course.name;
      const option = document.createElement("option");
      option.value = String(course.id);
      option.textContent = course.name;
      select.appendChild(option);
    }
  } catch (error) {
    // Leave the dropdown empty; the user can refresh
  }
}

// *** NEW *** (MDT-63) the logged-in user's assignments by id, filled by renderAssignments
let assignmentsById = {};

function renderAssignments(assignments) {
  const tableBody = document.getElementById("assignment-rows");
  const table = document.getElementById("assignment-table");
  const emptyText = document.getElementById("assignment-empty");
  tableBody.replaceChildren();

  // *** NEW *** (MDT-63) remember each assignment so a dashboard row can open it for editing
  assignmentsById = {};
  for (const assignment of assignments) {
    assignmentsById[assignment.id] = assignment;
  }

  if (assignments.length === 0) {
    table.hidden = true;
    emptyText.hidden = false;
    return;
  }

  table.hidden = false;
  emptyText.hidden = true;

  for (const assignment of assignments) {
    const row = document.createElement("tr");
    // *** NEW *** (MDT-26) completed rows are greyed out by the "completed" style
    if (assignment.is_completed) {
      row.classList.add("completed");
    }
    const cells = [
      assignment.title,
      coursesById[assignment.course_id] || "Unknown course",
      // *** NEW *** (MDT-63) friendly date
      formatFriendlyDate(assignment.due_date),
      assignment.estimated_hours + " h",
    ];
    for (const text of cells) {
      const cell = document.createElement("td");
      // *** NEW *** (MDT-26) only the information cells are crossed through, not the buttons
      cell.classList.add("info");
      cell.textContent = text;
      row.appendChild(cell);
    }

    // *** NEW *** (MDT-26) status column; (MDT-63) shown as a coloured pill
    const statusCell = document.createElement("td");
    const statusPill = document.createElement("span");
    statusPill.className = assignment.is_completed ? "pill done" : "pill";
    statusPill.textContent = assignment.is_completed ? "Done" : "To do";
    statusCell.appendChild(statusPill);
    row.appendChild(statusCell);

    // *** NEW *** (MDT-26) buttons: complete/reopen, edit, delete
    const actionCell = document.createElement("td");
    actionCell.classList.add("actions");

    const completeButton = document.createElement("button");
    completeButton.type = "button";
    // *** NEW *** (MDT-63) button styles
    completeButton.className = "secondary small";
    completeButton.textContent = assignment.is_completed ? "Mark not done" : "Mark done";
    completeButton.addEventListener("click", function () {
      toggleAssignmentComplete(assignment);
    });
    actionCell.appendChild(completeButton);

    const editButton = document.createElement("button");
    editButton.type = "button";
    // *** NEW *** (MDT-63)
    editButton.className = "secondary small";
    editButton.textContent = "Edit";
    editButton.addEventListener("click", function () {
      startEditingAssignment(assignment);
    });
    actionCell.appendChild(editButton);

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    // *** NEW *** (MDT-63)
    deleteButton.className = "danger small";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", function () {
      deleteAssignment(assignment);
    });
    actionCell.appendChild(deleteButton);

    row.appendChild(actionCell);
    tableBody.appendChild(row);
  }
}

// *** NEW *** (MDT-26) the id of the assignment being edited, or null when the form is adding a new one
let editingAssignmentId = null;
// *** NEW *** (MDT-26) whether the assignment being edited is completed, so saving an edit keeps its status
let editingAssignmentCompleted = false;

// *** NEW *** (MDT-26)
async function toggleAssignmentComplete(assignment) {
  const message = document.getElementById("assignment-message");
  try {
    // PUT replaces the whole assignment, so send every field with only the status flipped
    const response = await authFetch("/assignments/" + assignment.id, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        course_id: assignment.course_id,
        title: assignment.title,
        due_date: assignment.due_date,
        estimated_hours: assignment.estimated_hours,
        is_completed: !assignment.is_completed,
      }),
    });

    if (response.status === 200) {
      const verb = assignment.is_completed ? "Marked not done: " : "Marked done: ";
      setMessage(message, verb + assignment.title, false);
    } else if (response.status === 404) {
      setMessage(message, "That assignment no longer exists.", true);
    } else if (response.status !== 401) {
      setMessage(message, "Something went wrong. Please try again.", true);
    }
    await loadAssignments();
    // Completed work leaves the schedule, and reopened work comes back
    await loadSchedule();
  } catch (error) {
    setMessage(message, "Could not reach the server. Is the backend running?", true);
  }
}

// *** NEW *** (MDT-26)
function startEditingAssignment(assignment) {
  // Fill the form with the assignment and switch it into "edit" mode
  editingAssignmentId = assignment.id;
  editingAssignmentCompleted = assignment.is_completed;
  document.getElementById("assignment-course").value = String(assignment.course_id);
  document.getElementById("assignment-title").value = assignment.title;
  document.getElementById("assignment-due").value = assignment.due_date;
  document.getElementById("assignment-hours").value = assignment.estimated_hours;

  document.getElementById("assignment-form-heading").textContent = "Edit assignment: " + assignment.title;
  document.getElementById("assignment-submit").textContent = "Save changes";
  document.getElementById("assignment-cancel").hidden = false;
  setMessage(document.getElementById("assignment-message"), "", false);
  document.getElementById("assignment-form-heading").scrollIntoView({ behavior: "smooth" });
}

// *** NEW *** (MDT-26)
function stopEditingAssignment() {
  // Clear the form and switch it back to "add" mode
  editingAssignmentId = null;
  editingAssignmentCompleted = false;
  document.getElementById("assignment-title").value = "";
  document.getElementById("assignment-due").value = "";
  document.getElementById("assignment-hours").value = "";

  document.getElementById("assignment-form-heading").textContent = "Add an assignment";
  document.getElementById("assignment-submit").textContent = "Add assignment";
  document.getElementById("assignment-cancel").hidden = true;
}

// *** NEW *** (MDT-26)
async function deleteAssignment(assignment) {
  const message = document.getElementById("assignment-message");
  if (!window.confirm('Delete "' + assignment.title + '"? This cannot be undone.')) {
    return;
  }

  try {
    const response = await authFetch("/assignments/" + assignment.id, { method: "DELETE" });
    if (response.status === 204) {
      setMessage(message, "Deleted assignment: " + assignment.title, false);
      // If the deleted assignment was open in the form, leave edit mode
      if (editingAssignmentId === assignment.id) {
        stopEditingAssignment();
      }
    } else if (response.status === 404) {
      setMessage(message, "That assignment no longer exists.", true);
    } else if (response.status !== 401) {
      setMessage(message, "Something went wrong. Please try again.", true);
    }
    await loadAssignments();
    await loadSchedule();
  } catch (error) {
    setMessage(message, "Could not reach the server. Is the backend running?", true);
  }
}

async function loadAssignments() {
  try {
    const response = await authFetch("/assignments");
    if (!response.ok) {
      return;
    }
    renderAssignments(await response.json());
    // *** NEW *** (MDT-38) adding, editing, completing, or deleting an assignment changes the dashboard too
    await loadDashboard();
  } catch (error) {
    // Leave the list as it is; the user can refresh
  }
}

function formatTime(timeText) {
  // The server sends "09:00:00"; show "09:00"
  return timeText.slice(0, 5);
}

const availabilityMessage = document.getElementById("availability-message");

// *** NEW ***
const scheduleMessage = document.getElementById("schedule-message");

async function removeAvailabilityBlock(blockId) {
  try {
    const response = await authFetch("/availability/" + blockId, { method: "DELETE" });
    if (response.status === 204) {
      setMessage(availabilityMessage, "Time block removed.", false);
    } else if (response.status === 404) {
      setMessage(availabilityMessage, "That time block no longer exists.", true);
    } else if (response.status !== 401) {
      setMessage(availabilityMessage, "Something went wrong. Please try again.", true);
    }
    await loadAvailability();
    // *** NEW ***
    await loadSchedule();
  } catch (error) {
    setMessage(availabilityMessage, "Could not reach the server. Is the backend running?", true);
  }
}

function renderAvailability(blocks) {
  const tableBody = document.getElementById("availability-rows");
  const table = document.getElementById("availability-table");
  const emptyText = document.getElementById("availability-empty");
  tableBody.replaceChildren();

  if (blocks.length === 0) {
    table.hidden = true;
    emptyText.hidden = false;
    return;
  }

  table.hidden = false;
  emptyText.hidden = true;

  for (const block of blocks) {
    const row = document.createElement("tr");
    const cells = [
      DAY_NAMES[block.day_of_week],
      formatTime(block.start_time),
      formatTime(block.end_time),
    ];
    for (const text of cells) {
      const cell = document.createElement("td");
      cell.textContent = text;
      row.appendChild(cell);
    }

    const actionCell = document.createElement("td");
    // *** NEW *** (MDT-63) right-aligned like the assignment buttons
    actionCell.classList.add("actions");
    const removeButton = document.createElement("button");
    removeButton.type = "button";
    // *** NEW *** (MDT-63)
    removeButton.className = "danger small";
    removeButton.textContent = "Remove";
    removeButton.addEventListener("click", function () {
      removeAvailabilityBlock(block.id);
    });
    actionCell.appendChild(removeButton);
    row.appendChild(actionCell);

    tableBody.appendChild(row);
  }
}

async function loadAvailability() {
  try {
    const response = await authFetch("/availability");
    if (!response.ok) {
      return;
    }
    renderAvailability(await response.json());
  } catch (error) {
    // Leave the list as it is; the user can refresh
  }
}

// *** NEW ***
function renderSchedule(data) {
  const header = document.getElementById("schedule-header");
  const body = document.getElementById("schedule-body");
  const gridWrap = document.getElementById("schedule-scroll");
  const summary = document.getElementById("schedule-summary");
  const unscheduledSection = document.getElementById("schedule-unscheduled-section");
  const unscheduledList = document.getElementById("schedule-unscheduled");

  header.replaceChildren();
  body.replaceChildren();
  unscheduledList.replaceChildren();

  if (data.sessions.length === 0 && data.unscheduled.length === 0) {
    gridWrap.hidden = true;
    unscheduledSection.hidden = true;
    summary.textContent = "Nothing to schedule yet. Add assignments and availability times below.";
    return;
  }

  gridWrap.hidden = false;

  // *** NEW *** (MDT-63) today's column is highlighted
  const todayKey = toIsoDate(new Date());

  // One column per day of the 7-day plan
  for (let offset = 0; offset < 7; offset++) {
    const dayKey = addDaysIso(data.start_date, offset);

    const headerCell = document.createElement("th");
    // *** NEW *** (MDT-63) the label sits in a span so the highlighter stroke fits the text
    const headerLabel = document.createElement("span");
    headerLabel.textContent = dayKey === todayKey ? formatDayLabel(dayKey) + " (today)" : formatDayLabel(dayKey);
    headerCell.appendChild(headerLabel);
    header.appendChild(headerCell);

    const bodyCell = document.createElement("td");
    if (dayKey === todayKey) {
      headerCell.classList.add("today");
      bodyCell.classList.add("today");
    }
    const daySessions = data.sessions.filter(function (session) {
      return session.day === dayKey;
    });

    if (daySessions.length === 0) {
      // *** NEW *** (MDT-63) a quiet dash instead of plain text
      const dash = document.createElement("span");
      dash.className = "day-empty";
      dash.textContent = "—";
      bodyCell.appendChild(dash);
    }

    for (const session of daySessions) {
      // *** NEW *** (MDT-63) time, title, and course on separate lines
      const sessionBox = document.createElement("div");
      sessionBox.className = "session";
      if (session.is_overdue) {
        sessionBox.classList.add("overdue");
      }

      const timeLine = document.createElement("span");
      timeLine.className = "session-time";
      timeLine.textContent = formatTime(session.start_time) + " to " + formatTime(session.end_time);
      sessionBox.appendChild(timeLine);

      sessionBox.appendChild(document.createTextNode(session.title));

      const courseLine = document.createElement("span");
      courseLine.className = "session-course";
      courseLine.textContent = session.is_overdue ? session.course_name + ", overdue" : session.course_name;
      sessionBox.appendChild(courseLine);

      bodyCell.appendChild(sessionBox);
    }

    body.appendChild(bodyCell);
  }

  let summaryText =
    // *** NEW *** (MDT-63) friendly dates
    "Scheduled " + data.scheduled_hours + " hours from " + formatFriendlyDate(data.start_date) +
    " to " + formatFriendlyDate(data.end_date) + ".";
  if (data.unscheduled.length === 0) {
    summaryText += " Everything fits in your available time.";
  }
  // *** NEW *** (MDT-19) remind the student when the daily limit is shaping the plan
  if (data.max_daily_hours !== null && data.max_daily_hours !== undefined) {
    summaryText += " Daily limit: " + data.max_daily_hours + " h per day (change it in Settings).";
  }
  summary.textContent = summaryText;

  // Work that did not fit
  unscheduledSection.hidden = data.unscheduled.length === 0;
  for (const item of data.unscheduled) {
    const listItem = document.createElement("li");
    let text =
      // *** NEW *** (MDT-63) friendly date
      item.title + " (" + item.course_name + "), due " + formatFriendlyDate(item.due_date) + ": " + item.hours_short + " h short";
    if (item.is_overdue) {
      text += " - overdue";
      listItem.classList.add("overdue");
    }
    listItem.textContent = text;
    unscheduledList.appendChild(listItem);
  }
}

// *** NEW ***
async function loadSchedule() {
  const startInput = document.getElementById("schedule-start");
  if (startInput.value === "") {
    // The server may be a day ahead of the user, so default to the browser's own "today"
    startInput.value = toIsoDate(new Date());
  }

  // *** NEW *** (MDT-63) when the plan starts today, send the current time so time that
  // has already passed today is skipped (no sessions at 9:00 when it's already 21:00)
  let url = "/schedule?start=" + encodeURIComponent(startInput.value);
  const nowDate = new Date();
  if (startInput.value === toIsoDate(nowDate)) {
    const hours = String(nowDate.getHours()).padStart(2, "0");
    const minutes = String(nowDate.getMinutes()).padStart(2, "0");
    url += "&now=" + encodeURIComponent(hours + ":" + minutes);
  }

  try {
    const response = await authFetch(url);
    const data = await response.json();

    if (response.status === 200) {
      setMessage(scheduleMessage, "", false);
      renderSchedule(data);
    } else if (response.status === 422) {
      setMessage(scheduleMessage, "Please choose a valid start date.", true);
    } else if (response.status !== 401) {
      setMessage(scheduleMessage, "Could not load the schedule. Please try again.", true);
    }
  } catch (error) {
    setMessage(scheduleMessage, "Could not reach the server. Is the backend running?", true);
  }
}

// *** NEW ***
// ----- Navigation (MDT-14): the part of the web address after "#" picks the view -----
// *** NEW *** (MDT-18) "settings" added; (MDT-38) "dashboard" added first
const VIEWS = ["dashboard", "schedule", "assignments", "availability", "settings"];

// *** NEW ***
function showCurrentView() {
  const requested = window.location.hash.replace("#", "");
  // *** NEW *** (MDT-38) anything unknown (or no address) falls back to the dashboard
  const current = VIEWS.includes(requested) ? requested : "dashboard";

  for (const name of VIEWS) {
    document.getElementById("view-" + name).hidden = name !== current;

    const link = document.getElementById("nav-" + name);
    link.classList.toggle("active", name === current);
    if (name === current) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }
  }

  // *** NEW *** (MDT-38) refresh the dashboard whenever it is opened, so it always matches the latest data
  if (current === "dashboard" && getToken()) {
    loadDashboard();
  }
}

async function showLoggedInView(email) {
  document.getElementById("user-email").textContent = email;
  document.getElementById("logged-out-view").hidden = true;
  document.getElementById("logged-in-view").hidden = false;
  showCurrentView();
  // Courses first, so the assignment list can show course names
  await loadCourses();
  await loadAssignments();
  await loadAvailability();
  // *** NEW ***
  await loadSchedule();
  // *** NEW *** (MDT-18)
  await loadSettings();
}

function showLoggedOutView() {
  document.getElementById("logged-in-view").hidden = true;
  document.getElementById("logged-out-view").hidden = false;
  // Don't leave one user's data on the page after logging out
  document.getElementById("assignment-rows").replaceChildren();
  document.getElementById("assignment-course").replaceChildren();
  document.getElementById("availability-rows").replaceChildren();
  // *** NEW ***
  document.getElementById("schedule-header").replaceChildren();
  document.getElementById("schedule-body").replaceChildren();
  document.getElementById("schedule-unscheduled").replaceChildren();
  document.getElementById("schedule-summary").textContent = "";
  document.getElementById("schedule-message").textContent = "";
  document.getElementById("schedule-start").value = "";
  coursesById = {};
  // *** NEW *** (MDT-63)
  assignmentsById = {};
  // *** NEW *** (MDT-26) don't leave the form in edit mode for the next person who logs in
  stopEditingAssignment();
  // *** NEW *** (MDT-38)
  document.getElementById("dashboard-content").hidden = true;
  document.getElementById("dashboard-empty").hidden = true;
  for (const id of ["dashboard-overdue-rows", "dashboard-week-rows", "dashboard-later-rows", "dashboard-course-rows"]) {
    document.getElementById(id).replaceChildren();
  }
  // *** NEW *** (MDT-18)
  document.getElementById("settings-max-hours").value = "";
  document.getElementById("settings-current").textContent = "";
  document.getElementById("settings-message").textContent = "";
}

async function loadCurrentUser() {
  // Asks the backend who the saved token belongs to; falls back to the logged-out view
  const token = getToken();
  if (!token) {
    showLoggedOutView();
    return;
  }
  try {
    const response = await fetch(API_URL + "/auth/me", {
      headers: { Authorization: "Bearer " + token },
    });
    if (response.ok) {
      const user = await response.json();
      await showLoggedInView(user.email);
    } else {
      // Token is invalid or expired
      clearToken();
      showLoggedOutView();
    }
  } catch (error) {
    showLoggedOutView();
  }
}

// ❌ DELETED: (MDT-63) the "Check API connection" debugging button from MDT-41 was removed from the page,
// so its click handler is removed too. The deploy pipeline's health check now covers this.

// ----- Registration form (MDT-7) -----
const registerForm = document.getElementById("register-form");
const registerMessage = document.getElementById("register-message");

function describeValidationErrors(detailList) {
  // FastAPI sends a list of problems for 422 responses; turn them into plain sentences
  const messages = [];
  for (const item of detailList) {
    const field = item.loc[item.loc.length - 1];
    if (field === "email") {
      messages.push("Please enter a valid email address.");
    } else if (field === "password") {
      messages.push("Password must be between 8 and 72 characters.");
    } else {
      messages.push(item.msg);
    }
  }
  return messages.join(" ");
}

registerForm.addEventListener("submit", async function (event) {
  event.preventDefault();

  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;
  const confirmPassword = document.getElementById("confirm-password").value;

  if (email === "" || password === "") {
    setMessage(registerMessage, "Please fill in your email and password.", true);
    return;
  }
  if (password !== confirmPassword) {
    setMessage(registerMessage, "Passwords do not match.", true);
    return;
  }

  setMessage(registerMessage, "Creating your account...", false);

  try {
    const response = await fetch(API_URL + "/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: email, password: password }),
    });
    const data = await response.json();

    if (response.status === 201) {
      setMessage(registerMessage, "Account created for " + data.email + ". You can log in now.", false);
      registerForm.reset();
    } else if (response.status === 409) {
      setMessage(registerMessage, data.detail, true);
    } else if (response.status === 422) {
      setMessage(registerMessage, describeValidationErrors(data.detail), true);
    } else {
      setMessage(registerMessage, "Something went wrong. Please try again.", true);
    }
  } catch (error) {
    setMessage(registerMessage, "Could not reach the server. Is the backend running?", true);
  }
});

// ----- Login form (MDT-11) -----
const loginForm = document.getElementById("login-form");
const loginMessage = document.getElementById("login-message");

loginForm.addEventListener("submit", async function (event) {
  event.preventDefault();

  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;

  if (email === "" || password === "") {
    setMessage(loginMessage, "Please enter your email and password.", true);
    return;
  }

  setMessage(loginMessage, "Logging in...", false);

  try {
    const response = await fetch(API_URL + "/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: email, password: password }),
    });
    const data = await response.json();

    if (response.status === 200) {
      saveToken(data.access_token);
      loginForm.reset();
      setMessage(loginMessage, "", false);
      await loadCurrentUser();
    } else if (response.status === 401) {
      setMessage(loginMessage, data.detail, true);
    } else if (response.status === 422) {
      setMessage(loginMessage, "Please enter a valid email and password.", true);
    } else {
      setMessage(loginMessage, "Something went wrong. Please try again.", true);
    }
  } catch (error) {
    setMessage(loginMessage, "Could not reach the server. Is the backend running?", true);
  }
});

// ----- Log out -----
document.getElementById("logout-button").addEventListener("click", function () {
  clearToken();
  showLoggedOutView();
});

// ----- Add course form (MDT-23) -----
const courseForm = document.getElementById("course-form");
const courseMessage = document.getElementById("course-message");

courseForm.addEventListener("submit", async function (event) {
  event.preventDefault();

  const name = document.getElementById("course-name").value.trim();
  if (name === "") {
    setMessage(courseMessage, "Please enter a course name.", true);
    return;
  }

  try {
    const response = await authFetch("/courses", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: name }),
    });
    const data = await response.json();

    if (response.status === 201) {
      setMessage(courseMessage, "Added course: " + data.name, false);
      courseForm.reset();
      await loadCourses();
    } else if (response.status === 409) {
      setMessage(courseMessage, data.detail, true);
    } else if (response.status === 422) {
      setMessage(courseMessage, "Course name must be 1 to 100 characters.", true);
    } else if (response.status !== 401) {
      setMessage(courseMessage, "Something went wrong. Please try again.", true);
    }
  } catch (error) {
    setMessage(courseMessage, "Could not reach the server. Is the backend running?", true);
  }
});

// ----- Add assignment form (MDT-23) -----
const assignmentForm = document.getElementById("assignment-form");
const assignmentMessage = document.getElementById("assignment-message");

assignmentForm.addEventListener("submit", async function (event) {
  event.preventDefault();

  const courseId = document.getElementById("assignment-course").value;
  const title = document.getElementById("assignment-title").value.trim();
  const dueDate = document.getElementById("assignment-due").value;
  const hours = parseFloat(document.getElementById("assignment-hours").value);

  // Checks that can be done in the browser, before calling the API
  if (courseId === "") {
    setMessage(assignmentMessage, "Please add and select a course first.", true);
    return;
  }
  if (title === "") {
    setMessage(assignmentMessage, "Please enter a title.", true);
    return;
  }
  if (dueDate === "") {
    setMessage(assignmentMessage, "Please choose a due date.", true);
    return;
  }
  if (Number.isNaN(hours) || hours <= 0 || hours > 100) {
    setMessage(assignmentMessage, "Estimated hours must be more than 0 and at most 100.", true);
    return;
  }

  // *** NEW *** (MDT-26) the same form adds a new assignment (POST) or saves an edit (PUT)
  const isEditing = editingAssignmentId !== null;
  const body = {
    course_id: Number(courseId),
    title: title,
    due_date: dueDate,
    estimated_hours: hours,
  };
  if (isEditing) {
    // PUT replaces the whole assignment, so keep its current done / not done status
    body.is_completed = editingAssignmentCompleted;
  }

  try {
    const response = await authFetch(isEditing ? "/assignments/" + editingAssignmentId : "/assignments", {
      method: isEditing ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    // A 204 or an empty error has no body to read
    const data = await response.json().catch(function () { return {}; });

    // *** NEW *** (MDT-26) 201 = added, 200 = edit saved
    if (response.status === 201 || response.status === 200) {
      const verb = isEditing ? "Saved changes to: " : "Added assignment: ";
      setMessage(assignmentMessage, verb + data.title, false);
      stopEditingAssignment();
      await loadAssignments();
      await loadSchedule();
    } else if (response.status === 404) {
      setMessage(assignmentMessage, data.detail, true);
    } else if (response.status === 422) {
      setMessage(assignmentMessage, "Please check the title, due date, and hours.", true);
    } else if (response.status !== 401) {
      setMessage(assignmentMessage, "Something went wrong. Please try again.", true);
    }
  } catch (error) {
    setMessage(assignmentMessage, "Could not reach the server. Is the backend running?", true);
  }
});

// *** NEW *** (MDT-26) Cancel leaves edit mode without saving
document.getElementById("assignment-cancel").addEventListener("click", function () {
  stopEditingAssignment();
  setMessage(assignmentMessage, "", false);
});

// ----- Add availability form (MDT-29, overlap message from MDT-30) -----
const availabilityForm = document.getElementById("availability-form");

availabilityForm.addEventListener("submit", async function (event) {
  event.preventDefault();

  const day = document.getElementById("availability-day").value;
  const startTime = document.getElementById("availability-start").value;
  const endTime = document.getElementById("availability-end").value;

  // Checks that can be done in the browser, before calling the API
  if (startTime === "" || endTime === "") {
    setMessage(availabilityMessage, "Please choose a start time and an end time.", true);
    return;
  }
  if (endTime <= startTime) {
    setMessage(availabilityMessage, "End time must be after start time.", true);
    return;
  }

  try {
    const response = await authFetch("/availability", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        day_of_week: Number(day),
        start_time: startTime,
        end_time: endTime,
      }),
    });
    const data = await response.json();

    if (response.status === 201) {
      setMessage(
        availabilityMessage,
        "Added " + DAY_NAMES[data.day_of_week] + " " + formatTime(data.start_time) + " to " + formatTime(data.end_time) + ".",
        false
      );
      document.getElementById("availability-start").value = "";
      document.getElementById("availability-end").value = "";
      await loadAvailability();
      // *** NEW ***
      await loadSchedule();
    } else if (response.status === 409) {
      setMessage(availabilityMessage, data.detail, true);
    } else if (response.status === 422) {
      setMessage(availabilityMessage, "Please check the day and times. The end time must be after the start time.", true);
    } else if (response.status !== 401) {
      setMessage(availabilityMessage, "Something went wrong. Please try again.", true);
    }
  } catch (error) {
    setMessage(availabilityMessage, "Could not reach the server. Is the backend running?", true);
  }
});

// *** NEW ***
// ----- Schedule form (MDT-35) -----
const scheduleForm = document.getElementById("schedule-form");

// *** NEW ***
scheduleForm.addEventListener("submit", async function (event) {
  event.preventDefault();

  if (document.getElementById("schedule-start").value === "") {
    setMessage(scheduleMessage, "Please choose a start date.", true);
    return;
  }
  await loadSchedule();
});


// *** NEW ***
// Back, forward, and clicking a link all change the "#" part, which switches the view
// ----- Deadline dashboard (MDT-38) -----

// *** NEW *** (MDT-38) turns days_left into words
function describeDaysLeft(daysLeft) {
  if (daysLeft < -1) return Math.abs(daysLeft) + " days overdue";
  if (daysLeft === -1) return "1 day overdue";
  if (daysLeft === 0) return "Due today";
  if (daysLeft === 1) return "Due tomorrow";
  return daysLeft + " days left";
}

// *** NEW *** (MDT-63) jumps from the dashboard to the Assignments page with the assignment loaded in the form
function openAssignmentForEditing(assignmentId) {
  const assignment = assignmentsById[assignmentId];
  if (!assignment) {
    return;
  }
  window.location.hash = "#assignments";
  startEditingAssignment(assignment);
}

// *** NEW *** (MDT-38) fills one dashboard table with assignments
function fillDashboardRows(tbodyId, items) {
  const tbody = document.getElementById(tbodyId);
  tbody.replaceChildren();
  for (const item of items) {
    const row = document.createElement("tr");
    if (item.days_left < 0) {
      row.classList.add("overdue-row");
    }
    // *** NEW *** (MDT-63) clicking a row (or pressing Enter on it) opens that assignment for editing
    row.classList.add("clickable");
    row.tabIndex = 0;
    row.title = "Edit " + item.title;
    row.addEventListener("click", function () {
      openAssignmentForEditing(item.id);
    });
    row.addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        openAssignmentForEditing(item.id);
      }
    });
    const cells = [
      item.title,
      item.course_name,
      // *** NEW *** (MDT-63) friendly date
      formatFriendlyDate(item.due_date),
      describeDaysLeft(item.days_left),
      item.estimated_hours + " h",
    ];
    for (const text of cells) {
      const cell = document.createElement("td");
      cell.textContent = text;
      row.appendChild(cell);
    }
    tbody.appendChild(row);
  }
}

// *** NEW *** (MDT-38) a small progress bar for the course table
function makeProgressBar(percent) {
  const bar = document.createElement("div");
  bar.className = "progress small";
  const fill = document.createElement("div");
  fill.className = "progress-fill";
  fill.style.width = percent + "%";
  bar.appendChild(fill);
  return bar;
}

// *** NEW *** (MDT-38)
function renderDashboard(data) {
  const content = document.getElementById("dashboard-content");
  const empty = document.getElementById("dashboard-empty");

  if (data.total_assignments === 0) {
    content.hidden = true;
    empty.hidden = false;
    return;
  }
  content.hidden = false;
  empty.hidden = true;

  // Summary cards
  document.getElementById("dashboard-completed").textContent =
    data.completed_assignments + " of " + data.total_assignments;
  document.getElementById("dashboard-hours").textContent = data.hours_remaining + " h";
  document.getElementById("dashboard-week-count").textContent = data.due_this_week.length;
  document.getElementById("dashboard-overdue-count").textContent = data.overdue.length;
  // The overdue card turns red only when something is overdue
  document.getElementById("dashboard-overdue-card").classList.toggle("warning", data.overdue.length > 0);

  // Overall progress bar
  document.getElementById("dashboard-progress-text").textContent =
    "Overall progress: " + data.percent_complete + "% of assignments done";
  document.getElementById("dashboard-progress-fill").style.width = data.percent_complete + "%";

  // Lists of incomplete work, grouped by due date
  document.getElementById("dashboard-overdue-section").hidden = data.overdue.length === 0;
  fillDashboardRows("dashboard-overdue-rows", data.overdue);

  document.getElementById("dashboard-week-table").hidden = data.due_this_week.length === 0;
  document.getElementById("dashboard-week-empty").hidden = data.due_this_week.length !== 0;
  fillDashboardRows("dashboard-week-rows", data.due_this_week);

  document.getElementById("dashboard-later-section").hidden = data.later.length === 0;
  fillDashboardRows("dashboard-later-rows", data.later);

  // Progress by course
  const courseRows = document.getElementById("dashboard-course-rows");
  courseRows.replaceChildren();
  for (const course of data.courses) {
    const row = document.createElement("tr");

    // *** NEW *** (MDT-63) the course name with its progress bar underneath, then the count
    const nameCell = document.createElement("td");
    const nameText = document.createElement("div");
    nameText.textContent = course.name;
    nameCell.appendChild(nameText);
    const percent = course.total === 0 ? 0 : Math.round((course.completed * 100) / course.total);
    nameCell.appendChild(makeProgressBar(percent));
    row.appendChild(nameCell);

    const countCell = document.createElement("td");
    countCell.className = "nowrap";
    countCell.textContent = course.completed + " of " + course.total;
    row.appendChild(countCell);

    courseRows.appendChild(row);
  }
}

// *** NEW *** (MDT-38)
async function loadDashboard() {
  try {
    // Send the browser's own date, because the server may already be on tomorrow
    const response = await authFetch("/dashboard?today=" + toIsoDate(new Date()));
    if (response.ok) {
      renderDashboard(await response.json());
    }
  } catch (error) {
    // Leave the dashboard as it is; it refreshes the next time it is opened
  }
}

// ----- Settings: daily study limit (MDT-18) -----

// *** NEW *** (MDT-18)
function showCurrentLimit(maxDailyHours) {
  const current = document.getElementById("settings-current");
  const input = document.getElementById("settings-max-hours");
  if (maxDailyHours === null) {
    current.textContent = "Current limit: none. The schedule can use all of your free time.";
    input.value = "";
  } else {
    current.textContent = "Current limit: " + maxDailyHours + " hours per day.";
    input.value = maxDailyHours;
  }
}

// *** NEW *** (MDT-18)
async function loadSettings() {
  try {
    const response = await authFetch("/users/me/settings");
    if (response.ok) {
      const data = await response.json();
      showCurrentLimit(data.max_daily_hours);
    }
  } catch (error) {
    setMessage(document.getElementById("settings-message"), "Could not reach the server. Is the backend running?", true);
  }
}

// *** NEW *** (MDT-18) saves a limit, or removes it when maxDailyHours is null
async function saveDailyLimit(maxDailyHours) {
  const message = document.getElementById("settings-message");
  try {
    const response = await authFetch("/users/me/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ max_daily_hours: maxDailyHours }),
    });

    if (response.status === 200) {
      const data = await response.json();
      showCurrentLimit(data.max_daily_hours);
      if (data.max_daily_hours === null) {
        setMessage(message, "Daily limit removed.", false);
      } else {
        setMessage(message, "Saved: at most " + data.max_daily_hours + " hours per day.", false);
      }
      // The schedule changes when the limit changes
      await loadSchedule();
    } else if (response.status === 422) {
      setMessage(message, "Enter a number of hours more than 0 and at most 24.", true);
    } else if (response.status !== 401) {
      setMessage(message, "Something went wrong. Please try again.", true);
    }
  } catch (error) {
    setMessage(message, "Could not reach the server. Is the backend running?", true);
  }
}

// *** NEW *** (MDT-18)
document.getElementById("settings-form").addEventListener("submit", async function (event) {
  event.preventDefault();
  const message = document.getElementById("settings-message");
  const raw = document.getElementById("settings-max-hours").value.trim();

  // An empty box means "no limit"
  if (raw === "") {
    await saveDailyLimit(null);
    return;
  }

  const hours = Number(raw);
  if (!(hours > 0 && hours <= 24)) {
    setMessage(message, "Enter a number of hours more than 0 and at most 24.", true);
    return;
  }
  await saveDailyLimit(hours);
});

// *** NEW *** (MDT-18)
document.getElementById("settings-remove").addEventListener("click", async function () {
  await saveDailyLimit(null);
});

window.addEventListener("hashchange", showCurrentView);

// On page load, check whether a saved token is still valid
loadCurrentUser();