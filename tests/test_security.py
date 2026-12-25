
import pytest
import app as app_module
from unittest.mock import MagicMock


# Fake authentication tokens
@pytest.fixture
def client(monkeypatch):
    fake_secrets = {
        "viewer_token": "fake-viewer-token",
        "admin_token": "fake-admin-token"
    }

    monkeypatch.setattr(
        app_module,
        "read_secret",
        lambda name: fake_secrets[name]
    )

    monkeypatch.setitem(
        app_module.app.config, "TESTING", True
    )

    with app_module.app.test_client() as client:
        yield client


# Mock MySQL database
@pytest.fixture
def mock_db(monkeypatch):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchall.return_value = [
        {
            "id": 1,
            "name": "Test Student",
            "course": "Security"
        }
    ]

    cursor.rowcount = 1

    monkeypatch.setattr(
        app_module,
        "get_db_connection",
        lambda: connection
    )

    return connection, cursor


# Test missing authentication token
def test_missing_token(client, mock_db):
    response = client.get("/students")

    assert response.status_code == 401
    mock_db[0].cursor.assert_not_called()


# Test invalid authentication token
def test_invalid_token(client, mock_db):
    response = client.get(
        "/students",
        headers={
            "Authorization": "Bearer invalid-token"
        }
    )

    assert response.status_code == 401
    mock_db[0].cursor.assert_not_called()


# Test viewer write restrictions
@pytest.mark.parametrize("method,path", [
    ("POST", "/students"),
    ("PUT", "/students/1"),
    ("DELETE", "/students/1")
])
def test_viewer_cannot_write(client, mock_db, method, path):
    response = client.open(
        path,
        method=method,
        headers={
            "Authorization": "Bearer fake-viewer-token"
        },
        json={
            "name": "Test Student",
            "course": "Security"
        }
    )

    assert response.status_code == 403
    mock_db[0].cursor.assert_not_called()
    mock_db[0].commit.assert_not_called()


# Test viewer and admin read permissions
@pytest.mark.parametrize("role", ["viewer", "admin"])
def test_authorized_read(client, mock_db, role):
    response = client.get(
        "/students",
        headers={
            "Authorization": f"Bearer fake-{role}-token"
        }
    )

    assert response.status_code == 200
    assert response.get_json()[0]["name"] == "Test Student"


# Test administrator write permissions
@pytest.mark.parametrize("method,path,expected", [
    ("POST", "/students", 201),
    ("PUT", "/students/1", 200),
    ("DELETE", "/students/1", 200)
])
def test_admin_can_write(client, mock_db, method, path, expected):
    connection, cursor = mock_db

    response = client.open(
        path,
        method=method,
        headers={
            "Authorization": "Bearer fake-admin-token"
        },
        json={
            "name": "Test Student",
            "course": "Security"
        }
    )

    assert response.status_code == expected
    cursor.execute.assert_called_once()
    connection.commit.assert_called_once()
