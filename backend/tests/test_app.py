import json
import time
import app as backend
from unittest.mock import patch, MagicMock
import pytest


# ------------------------------------------------------------
# Pytest fixture: reset circuit breaker before every test
# ------------------------------------------------------------
@pytest.fixture(autouse=True)
def reset_circuit_breaker():
    backend.consecutive_failures = 0
    backend.circuit_open = False
    backend.circuit_open_until = 0


# ------------------------------------------------------------
# Helper: create Flask test client once
# ------------------------------------------------------------
def create_client():
    backend.app.config["TESTING"] = True
    return backend.app.test_client()


# ------------------------------------------------------------
# Test: Missing message field → 400 error
# ------------------------------------------------------------
def test_missing_message():
    client = create_client()

    response = client.post("/groq", json={})
    assert response.status_code == 400
    assert "error" in response.json


# ------------------------------------------------------------
# Test: Primary model returns success → backup not used
# ------------------------------------------------------------
@patch("app.call_groq_api")
def test_primary_success(mock_groq):
    client = create_client()

    # Mock primary model success
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "Primary OK"}}]
    }

    mock_groq.return_value = mock_response

    response = client.post("/groq", json={"message": "hello"})

    assert response.status_code == 200
    assert response.json["response"] == "Primary OK"

    # Ensure primary model called once
    mock_groq.assert_called_once()


# ------------------------------------------------------------
# Test: Primary fails → backup succeeds (failover)
# ------------------------------------------------------------
@patch("app.call_groq_api")
def test_failover_to_backup(mock_groq):
    client = create_client()

    # Primary fails (500)
    primary_fail = MagicMock()
    primary_fail.status_code = 500
    primary_fail.text = "primary error"

    # Backup succeeds
    backup_ok = MagicMock()
    backup_ok.status_code = 200
    backup_ok.json.return_value = {
        "choices": [{"message": {"content": "Backup OK"}}]
    }

    mock_groq.side_effect = [primary_fail, backup_ok]

    response = client.post("/groq", json={"message": "hello"})

    assert response.status_code == 200
    assert response.json["response"] == "Backup OK"


# ------------------------------------------------------------
# Test: Primary fails repeatedly → circuit breaker opens
# ------------------------------------------------------------
@patch("app.call_groq_api")
def test_circuit_breaker_opens(mock_groq):
    client = create_client()

    fail_resp = MagicMock()
    fail_resp.status_code = 500
    fail_resp.text = "fail"

    backup_ok = MagicMock()
    backup_ok.status_code = 200
    backup_ok.json.return_value = {
        "choices": [{"message": {"content": "Backup OK"}}]
    }

    # Simulate 3 primary failures (each followed by backup success)
    mock_groq.side_effect = [
        fail_resp, backup_ok,        # 1st failure
        fail_resp, backup_ok,        # 2nd failure
        fail_resp, backup_ok,        # 3rd failure → breaker opens
    ]

    for _ in range(3):
        client.post("/groq", json={"message": "hello"})

    assert backend.circuit_open is True
    assert backend.consecutive_failures >= backend.FAILURE_THRESHOLD


# ------------------------------------------------------------
# Test: Circuit breaker open → primary skipped, backup used directly
# ------------------------------------------------------------
@patch("app.call_groq_api")
def test_circuit_breaker_skips_primary(mock_groq):
    client = create_client()

    # Force circuit into open state
    backend.circuit_open = True
    backend.circuit_open_until = time.time() + 100

    backup_ok = MagicMock()
    backup_ok.status_code = 200
    backup_ok.json.return_value = {
        "choices": [{"message": {"content": "Backup Direct"}}]
    }

    mock_groq.return_value = backup_ok

    response = client.post("/groq", json={"message": "hello"})

    assert response.status_code == 200
    assert response.json["response"] == "Backup Direct"

    # Should be called only once (backup)
    mock_groq.assert_called_once()


# ------------------------------------------------------------
# Test: Both primary & backup fail → 500 error
# ------------------------------------------------------------
@patch("app.call_groq_api")
def test_both_models_fail(mock_groq):
    client = create_client()

    # Primary fails
    primary_fail = MagicMock()
    primary_fail.status_code = 500
    primary_fail.text = "primary error"

    # Backup also fails
    backup_fail = MagicMock()
    backup_fail.status_code = 500
    backup_fail.text = "backup error"

    mock_groq.side_effect = [primary_fail, backup_fail]

    response = client.post("/groq", json={"message": "hello"})

    assert response.status_code == 500
    assert "Both primary and backup models failed" in response.json["error"]
