# StudyStack

A study planner for college students. StudyStack tracks courses and assignments, lets students enter the times they are free to study each week, and generates a 7-day study schedule built around those real free times. A dashboard shows what's overdue, what's due soon, and how far along the student is, and a daily study limit keeps any one day from being overloaded.

- **Live app:** https://studystack-frontend-758742302139.us-central1.run.app
- **API docs (live):** https://studystack-backend-758742302139.us-central1.run.app/docs

> **Note:** the live demo uses a Google Cloud free-trial database that lasts 30 days. After the trial ends and the database is removed, the deployed app may stop working. The whole app runs locally with one command (see [Running locally](#running-locally)).

## Project status

**The project is complete: 3 sprints, 15 user stories, 66 story points, 92 automated tests.**

| Sprint | Focus | Stories | Points |
|---|---|---|---|
| Sprint 1 (MVP) | Core features, Docker, first cloud deployment | 8 | 38 |
| Sprint 2 (CI/CD) | Automated tests and a GitHub Actions pipeline that deploys to Cloud Run | 3 | 16 |
| Sprint 3 (Features & Polish) | Edit/complete/delete, daily study limit, deadline dashboard, redesign and bug fixes | 4 | 12 |

| Feature | Sprint |
|---|---|
| Registration and login (bcrypt password hashing, JWT tokens) | 1 |
| Courses and assignments (each user sees only their own data) | 1 |
| Availability settings (weekly time blocks, several per day, overlapping blocks rejected) | 1 |
| Schedule generator (earliest deadline first, shows work that does not fit) | 1 |
| Weekly calendar view and navigation | 1 |
| Docker and docker-compose (backend, frontend, and database start with one command) | 1 |
| Deployment to Google Cloud Run with a Cloud SQL database | 1 |
| Automated testing with pytest | 2 (53 tests), 3 (92 tests) |
| CI/CD with GitHub Actions: tests on every pull request, automatic deploy to Cloud Run when tests pass on `main` | 2 |
| Editing, completing, and deleting assignments (completed work leaves the schedule) | 3 |
| Daily study limit: the schedule never plans more than the chosen hours on any one day | 3 |
| Deadline dashboard: overdue work, what's due in the next 7 days, overall and per-course progress | 3 |
| Professional, consistent design that works on phones | 3 |
| Schedule skips time that has already passed today | 3 |

## Screenshots

**Dashboard**, the first page after logging in: what's overdue, what's due in the next 7 days, and progress overall and by course. Clicking an assignment opens it for editing.

![Dashboard](docs/screenshots/dashboard.png)

**Weekly schedule:** today's column is highlighted, overdue work is red, and no day goes past the 3-hour daily limit set in Settings.

![Weekly schedule](docs/screenshots/schedule.png)

**Assignments:** add courses and assignments, then mark them done, edit, or delete them.

![Assignments](docs/screenshots/assignments.png)

**Availability:** the times the student is free each week, several blocks per day, with overlap checking.

![Availability](docs/screenshots/availability.png)

**Settings:** the daily study limit.

![Settings](docs/screenshots/settings.png)

**Welcome page** and **phone view**:

![Welcome page](docs/screenshots/welcome.png)

<img src="docs/screenshots/mobile.png" alt="Dashboard on a phone" width="300">

## How the schedule generator works

1. Each weekly availability block is repeated on its matching dates across a 7-day window. Blocks that touch (for example 09:00 to 11:00 and 11:00 to 12:00) are merged into one free slot.
2. If the plan starts today, free time that has already passed is skipped, and a slot in progress starts at the next quarter hour.
3. Free slots are filled in time order. In each slot, the incomplete assignment with the earliest due date that still needs time and can still be finished by its due date gets the time first.
4. Work is split across slots when needed. Overdue assignments are scheduled first and may use any slot.
5. If the student set a daily study limit, minutes already planned are tracked per day, and once a day reaches the limit the rest of its free time is left empty.
6. Work that does not fit is reported as hours short, so the student can see the shortfall instead of a silently incomplete plan.

The scheduling logic lives in `backend/app/scheduler.py`, separate from the web code, and is covered by its own unit tests (`test_scheduler.py`, `test_build_schedule.py`, `test_daily_limit.py`, and `test_past_time.py`).

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Plain HTML, CSS, and JavaScript, served by nginx (one stylesheet; Bricolage Grotesque and Atkinson Hyperlegible fonts) |
| Backend | Python, FastAPI, SQLAlchemy |
| Database | PostgreSQL (16 in docker-compose, Cloud SQL PostgreSQL 18 in the cloud) |
| Authentication | bcrypt password hashing, JWT tokens |
| Tests | pytest, FastAPI TestClient, in-memory SQLite test database |
| Containers | Docker, docker-compose |
| CI/CD | GitHub Actions |
| Hosting | Google Cloud Run, Artifact Registry, Cloud Build, Cloud SQL |
| Project management | Jira (stories, epics, sprints) and Confluence (documentation) |
| AI development tools | Claude (see [AI tool usage](#ai-tool-usage)) |

## Architecture

```
Browser
   |
   v
Frontend: nginx serving static HTML/JS      (Cloud Run)
   |  calls the API with a login token
   v
Backend: FastAPI                            (Cloud Run)
   |  Cloud SQL connection
   v
PostgreSQL                                  (Cloud SQL)
```

## Running locally

Requirements: [Docker Desktop](https://www.docker.com/products/docker-desktop/) and Git.

```bash
git clone https://github.com/mkoenen04/studystack.git
cd studystack
docker compose up --build
```

Then open:

- App: http://localhost:3000
- API docs: http://localhost:8080/docs

Stop everything with `docker compose down`. Add `-v` to also delete the local database data. After changing frontend files, rebuild with `docker compose up --build`; nginx sends `Cache-Control: no-cache`, so a normal reload picks up the new files.

The passwords and the secret key in `docker-compose.yml` are for local development only.

## Running the tests

The tests do not need Docker or PostgreSQL. Each test gets its own fresh, empty in-memory SQLite database (set up in `backend/tests/conftest.py`), so tests never touch real data.

```bash
cd backend
pip install -r requirements.txt
python -m pytest -v
```

Or, with the Docker stack running: `docker compose exec backend python -m pytest -q`

There are 92 tests:

| File | Tests | What it covers |
|---|---|---|
| `test_scheduler.py` | 9 | Turning weekly availability blocks into free time slots |
| `test_build_schedule.py` | 13 | The earliest-deadline-first scheduling algorithm, including close deadlines and work that does not fit |
| `test_health.py` | 4 | Health check and a basic register-then-login flow |
| `test_auth.py` | 9 | Registration validation, duplicate and case-insensitive emails, login failures, valid and invalid tokens |
| `test_courses_assignments.py` | 8 | Courses and assignments, duplicates, due-date order, and each user seeing only their own data |
| `test_availability_schedule.py` | 10 | Availability blocks (overlap, touching, delete) and the `/schedule` endpoint |
| `test_edit_complete_delete.py` | 11 | Editing, completing, and deleting assignments, and other users' data staying protected |
| `test_daily_limit.py` | 12 | The daily study limit in the scheduler, the settings endpoints, and `/schedule` |
| `test_dashboard.py` | 9 | The dashboard: grouping by due date, days left, progress, and per-course progress |
| `test_past_time.py` | 7 | Skipping free time that has already passed today |

## CI/CD pipeline

The workflow in `.github/workflows/deploy.yml` runs on GitHub Actions:

```
Pull request into main  -->  Run backend tests
                                (pass/fail shown on the pull request)

Merge into main  -->  Run backend tests  -->  Build and deploy to Cloud Run
                         | fail                  1. Build backend and frontend images
                         v                       2. Push them to Artifact Registry (tagged with the commit ID)
                    Deploy is skipped,           3. Deploy both Cloud Run services
                    the live app is unchanged    4. Health check: fail the run if /health does not answer
```

- **Tests gate the deploy.** The deploy job only runs after the test job passes, and only on `main`. This was proven in practice: the first pipeline run failed because a dependency (`httpx`) had not been committed, and the deploy was skipped.
- **Only the image changes on deploy.** Each Cloud Run service keeps its existing settings (database connection, secret key, allowed origins, API address).
- **Secrets stay out of the code.** GitHub Actions logs in to Google Cloud with a dedicated service account, `github-actions-deployer`, that only has the roles needed to deploy (Cloud Run Admin, Artifact Registry Writer, Service Account User). Its key and the project settings are stored as GitHub repository secrets:

| Secret | Purpose |
|---|---|
| `GCP_SA_KEY` | Service account key (JSON) |
| `GCP_PROJECT_ID` | Google Cloud project ID |
| `GCP_REGION` | Region, `us-central1` |

## Project structure

```
studystack/
|-- .github/
|   `-- workflows/
|       `-- deploy.yml      CI/CD pipeline: test, build, deploy, health check
|-- backend/
|   |-- app/
|   |   |-- main.py         API endpoints and login check
|   |   |-- models.py       Database tables (users, courses, assignments, availability_blocks)
|   |   |-- schemas.py      Request and response shapes
|   |   |-- security.py     Password hashing and JWT tokens
|   |   |-- scheduler.py    Free slots and the scheduling algorithm
|   |   `-- database.py     Database connection
|   |-- tests/
|   |   |-- conftest.py     Test client and in-memory test database
|   |   `-- test_*.py       Scheduler unit tests and API endpoint tests
|   |-- pytest.ini          Test settings
|   |-- Dockerfile
|   `-- requirements.txt
|-- frontend/
|   |-- index.html          Single page: welcome page, navbar, and the five views
|   |-- css/style.css       The stylesheet for every page
|   |-- js/app.js           Page logic and API calls
|   |-- nginx/default.conf.template   Web server settings (API address, no-cache)
|   `-- Dockerfile
|-- docs/screenshots/       Screenshots used in this README
|-- docker-compose.yml
`-- README.md
```

## API endpoints

All endpoints except `/health`, `/`, `/auth/register`, and `/auth/login` need an `Authorization: Bearer <token>` header.

| Method and path | Purpose |
|---|---|
| `GET /health` | Health check |
| `POST /auth/register` | Create an account (409 if the email is taken) |
| `POST /auth/login` | Log in and receive a token |
| `GET /auth/me` | The logged-in user |
| `GET /users/me/settings`, `PUT /users/me/settings` | Read and save the daily study limit (`null` = no limit) |
| `POST /courses`, `GET /courses` | Add and list the user's courses |
| `POST /assignments`, `GET /assignments` | Add and list the user's assignments (sorted by due date) |
| `PUT /assignments/{id}` | Edit an assignment, including marking it done |
| `DELETE /assignments/{id}` | Delete an assignment |
| `POST /availability`, `GET /availability` | Add and list weekly time blocks (409 on overlap) |
| `DELETE /availability/{id}` | Remove a time block |
| `GET /schedule?start=YYYY-MM-DD&now=HH:MM` | The 7-day plan and the work that did not fit; `now` skips time already passed on the start day |
| `GET /dashboard?today=YYYY-MM-DD` | Progress, hours left, overdue / this week / later lists, and per-course progress |

Another user's assignment, course, or time block always returns 404, the same as one that doesn't exist.

The daily study limit added a column (`users.max_daily_hours`) to an existing table. Because `create_all` never changes existing tables, the backend adds the column on startup with `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, which is safe to run every time.

## Configuration

Settings come from environment variables, so no addresses or secrets are written in the code.

| Service | Variable | Purpose | Default (local) |
|---|---|---|---|
| Backend | `DATABASE_URL` | Database connection | Local PostgreSQL |
| Backend | `SECRET_KEY` | Signs login tokens | A development-only value |
| Backend | `ALLOWED_ORIGINS` | Frontend addresses allowed to call the API (comma separated) | `http://localhost:3000` |
| Backend and frontend | `PORT` | Port to listen on | `8080` |
| Frontend | `API_URL` | Address of the backend, served to the page as `/js/config.js` | `http://localhost:8080` |

## Deployment to Google Cloud Run (manual)

Deployments now happen automatically through the [CI/CD pipeline](#cicd-pipeline). The steps below are how the first deployment was set up by hand from Cloud Shell, and they are still needed once for a new Google Cloud project. Replace `PROJECT_ID` with your project ID.

1. Create a project and enable the APIs: `gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com sqladmin.googleapis.com`
2. Create an image repository:
   `gcloud artifacts repositories create studystack --repository-format=docker --location=us-central1`
3. Create a Cloud SQL PostgreSQL instance named `studystack-db`, a database named `studystack`, and a user named `studystack` with a generated password. Keep the password out of Git.
4. Build and store both images:
   ```bash
   gcloud builds submit backend --tag us-central1-docker.pkg.dev/PROJECT_ID/studystack/backend:v1
   gcloud builds submit frontend --tag us-central1-docker.pkg.dev/PROJECT_ID/studystack/frontend:v1
   ```
5. Deploy the backend with the database attached. The settings go in a temporary file that is never committed:
   ```yaml
   # backend-env.yaml
   DATABASE_URL: "postgresql+psycopg2://studystack:<password>@/studystack?host=/cloudsql/PROJECT_ID:us-central1:studystack-db"
   SECRET_KEY: "<long random value>"
   ALLOWED_ORIGINS: "http://localhost:3000"
   ```
   ```bash
   gcloud run deploy studystack-backend \
     --image us-central1-docker.pkg.dev/PROJECT_ID/studystack/backend:v1 \
     --region us-central1 --allow-unauthenticated \
     --add-cloudsql-instances PROJECT_ID:us-central1:studystack-db \
     --env-vars-file backend-env.yaml
   ```
6. Deploy the frontend, pointing it at the backend's address:
   ```bash
   gcloud run deploy studystack-frontend \
     --image us-central1-docker.pkg.dev/PROJECT_ID/studystack/frontend:v1 \
     --region us-central1 --allow-unauthenticated \
     --set-env-vars API_URL=<backend address>
   ```
7. Allow the frontend to call the backend. Each Cloud Run service has two web addresses, so include both:
   ```bash
   gcloud run services update studystack-backend --region us-central1 \
     --update-env-vars "^@^ALLOWED_ORIGINS=<frontend address 1>,<frontend address 2>"
   ```

## Git workflow

- Every story is built on a feature branch (`feature/MDT-<number>-<name>`) and merged into `main` through a pull request.
- Commit messages start with the Jira ticket they belong to, for example `MDT-33: add earliest-deadline-first scheduling algorithm with unit tests`.

| Pull request | Story |
|---|---|
| #1 | MDT-39: Containerization in Docker |
| #2 | MDT-4: User registration |
| #3 | MDT-8: User login |
| #4 | MDT-20: Course and assignment entry |
| #5 | MDT-27: Availability settings |
| #6 | MDT-31: Weekly schedule generator |
| #7 | MDT-43: Initial Cloud Run deployment |
| #8 | MDT-13: Basic navigation |
| #9 | MDT-47: Automated testing |
| #10 | MDT-51: CI/CD pipeline with GitHub Actions |
| #11 | MDT-56: README and AI documentation |
| #12 | MDT-24: Edit, complete, and delete assignments |
| #13 | MDT-16: Daily study limit |
| #14 | MDT-36: Deadline dashboard |
| #15 | MDT-38: Dashboard JavaScript left out of #14 |
| #16 | MDT-63: UI polish and bug fixes |

Since Sprint 2, every pull request into `main` must pass the automated tests, shown as a check on the pull request, before it is merged. In Sprint 3, each feature's tests were included in the same pull request as the feature.

## AI tool usage

I used Claude as a pair programmer throughout all three sprints. It drafted code and setup steps. I ran everything, tested each piece, and decided what to keep. Each use is also logged, with dates, on the Confluence page **AI Tool Usage Log**.

| Area | What AI was used for | How I checked and changed it |
|---|---|---|
| Docker and compose (MDT-39) | Dockerfiles for the backend and frontend, docker-compose with PostgreSQL | Built and ran the containers; fixed empty files caused by unsaved edits |
| Registration and login (MDT-4, MDT-8) | Database model, password hashing, token creation, protected route, forms | Confirmed in PostgreSQL that passwords are stored as bcrypt hashes; tested valid, tampered, and missing tokens; fixed a database driver error (`psycopg` vs `psycopg2`) |
| Courses and assignments (MDT-20) | Models, endpoints, forms, and the assignment list | Tested validation and duplicates; tested with two users to confirm each sees only their own data |
| Availability (MDT-27) | Model, endpoints, form, and overlap validation | Noticed the first model (hours per day) could not support the planned overlap rule and had it replaced with time blocks; tested overlapping, touching, and contained blocks |
| Schedule generator (MDT-31) | Proposed the scheduling approach; wrote the algorithm, tests, endpoint, and calendar view | Approved the approach before any code; calculated a test scenario by hand and compared it with the API result; 22 unit tests |
| Navigation (MDT-13) | Pointed out the Jira subtasks assumed React and adapted them to plain JavaScript; wrote the views and navbar | Tested view switching, back, refresh, logged-out access, and logout |
| Cloud deployment (MDT-43) | Step-by-step Google Cloud setup, the configuration changes, and deploy commands | Checked costs before creating the database and set a budget alert; diagnosed the two-addresses CORS problem; replaced a database password that appeared in a screenshot |
| Automated testing (MDT-47) | Designed the test setup (a fresh in-memory SQLite database per test, swapped in for the real database) and wrote 31 API endpoint tests | Ran the full suite locally (53 passed); reviewed each test against the API's expected status codes; fixed `pytest` not being found on Windows by running `python -m pytest` |
| CI/CD pipeline (MDT-51) | Wrote the GitHub Actions workflow based on my manual deployment steps, and the service account setup commands | Created the service account and GitHub secrets myself; the first run caught an uncommitted dependency and correctly skipped the deploy; fixed a login failure caused by a badly pasted key by downloading the key file and pasting it from a text editor |

| Edit, complete, delete (MDT-24) | PUT and DELETE endpoints, Mark done / Edit / Delete buttons, an edit mode for the form, and 11 tests | Ran the tests (64 passed) and tested each button in the browser; diagnosed missing buttons as the browser using old JavaScript |
| Daily study limit (MDT-16) | Settings endpoints and page, the scheduler cap, a startup migration for the new database column, and 12 tests | Ran the tests (76 passed); the migration was tested against an existing PostgreSQL database before deploying; checked the live site afterward |
| Deadline dashboard (MDT-36) | Summary endpoint, dashboard page, and 9 tests | Ran the tests (85 passed); noticed the live Dashboard didn't load and found that `app.js` had been left out of PR #14, then fixed it in PR #15 |
| Redesign and bug fixes (MDT-63) | Design plan, stylesheet and page layout, the past-time scheduling fix with 7 tests, and the no-cache server setting | Reviewed the design; layout problems found in screenshots were fixed before the PR; pasted a config file by hand when the download looked empty and checked it with `git diff`; ran the tests (92 passed) |

Where AI output needed correcting: the database driver name, the first availability design, the Jira-versus-React mismatch, and browser caching that made a working change look broken. In Sprint 2, the AI-suggested way of copying the service account key out of the terminal kept failing, and downloading the key file worked instead. In Sprint 3, Claude's own browser check caught a missing `</style>` tag in its first dashboard draft that blanked the page, and its screenshots showed layout problems in the first redesign (cramped columns, wrapping dates, and a page wider than a phone screen) that were fixed before the pull request.

## Known limitations and next steps

- The scheduler fills the earliest free time first and respects the daily limit, but doesn't yet weight assignments by priority.
- Login tokens are kept in the browser's `localStorage` for simplicity; httpOnly cookies would be safer.
- Secrets are stored as Cloud Run environment variables; Secret Manager would be better.
- GitHub Actions logs in to Google Cloud with a service account key; Workload Identity Federation would avoid storing a key at all.
- Tests run against SQLite, while production uses PostgreSQL, so a database-specific difference could slip through. Running the CI tests against a PostgreSQL service would close that gap.
- The page fonts load from Google Fonts; without internet access, the browser falls back to a system font.

## Project documentation

- Jira project: https://meredithkoenen.atlassian.net/jira/software/projects/MDT/issues
- Confluence space: https://studystack-moderntech.atlassian.net/wiki/spaces/~712020ab0790d8c52c4880a51bff7de3c785c3/overview (sprint logs, sprint reviews and retrospectives, decisions, the AI tool usage log, and issues and fixes)