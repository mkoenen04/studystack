# *** NEW ***
# Smoke tests that prove the test setup works


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200


def test_register_then_login(client):
    register = client.post("/auth/register", json={"email": "a@example.com", "password": "password123"})
    assert register.status_code == 201

    login = client.post("/auth/login", json={"email": "a@example.com", "password": "password123"})
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_courses_require_login(client):
    response = client.get("/courses")
    assert response.status_code in (401, 403)


def test_logged_in_user_starts_with_no_courses(client, auth_headers):
    response = client.get("/courses", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == []