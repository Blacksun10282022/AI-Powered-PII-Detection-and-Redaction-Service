from backend.main import app
from fastapi.testclient import TestClient


def test_redact_endpoint_returns_stable_schema() -> None:
    client = TestClient(app)

    response = client.post(
        "/v1/redact",
        json={"text": "Student ID 540123456, email jane@sydney.edu.au", "mode": "block"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "block"
    assert data["taxonomy_version"] == "v1"
    assert data["policy_version"] == "v1"
    assert "redacted_text" in data
    assert "spans" in data
    assert any(span["label"] == "student_id" for span in data["spans"])


def test_redact_file_endpoint_accepts_raw_text_file() -> None:
    client = TestClient(app)

    response = client.post(
        "/v1/redact-file?mode=block",
        content=b"Student ID 540123456, email jane@sydney.edu.au",
        headers={"X-Filename": "note.txt", "Content-Type": "text/plain"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["document"]["parser"] == "text"
    assert data["redaction"]["mode"] == "block"
    assert any(span["label"] == "student_id" for span in data["redaction"]["spans"])
