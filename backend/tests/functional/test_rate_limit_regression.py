"""Regression tests for global rate limiting behavior."""

from io import BytesIO

from app.api import validation_routes


def test_development_mode_disables_rate_limiting(monkeypatch):
    """Development startup should not attach the limiter or return 429."""
    monkeypatch.delenv("FLASK_TESTING", raising=False)
    monkeypatch.setenv("FLASK_ENV", "development")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")

    from app import create_app

    app = create_app()

    assert app.config["RATELIMIT_ENABLED"] is False
    assert getattr(app, "limiter", None) is None


def test_documents_validate_options_preflight_returns_success(client):
    """CORS preflight for documents validate alias must not run POST validation logic."""
    response = client.options("/api/documents/validate")

    assert response.status_code == 200


def test_profiles_polling_does_not_block_login(client, test_user):
    """Profiles polling should not trigger global 429 before login."""
    statuses = [client.get("/api/profiles/").status_code for _ in range(60)]

    assert all(status == 200 for status in statuses), statuses

    login_response = client.post(
        "/api/auth/login",
        json={"email": test_user.email, "password": "TestPassword123!"},
    )

    assert login_response.status_code == 200, login_response.get_json()


def test_login_rate_limit_returns_json_error(client):
    """Login rate limit responses should stay JSON for SPA clients."""
    last_response = None

    for _ in range(12):
        last_response = client.post(
            "/api/auth/login",
            json={
                "email": "missing@example.com",
                "password": "wrong-password",
            },
        )

    assert last_response is not None
    assert last_response.status_code == 429
    assert last_response.is_json
    assert last_response.get_json()["error"] == ("Слишком много запросов. Повторите попытку позже.")


def test_validation_check_uses_bgpu_default_profile(client, monkeypatch):
    """Validation route should use BGPU profile when profile_id is omitted."""
    captured = {}

    def fake_load_profile(profile_id):
        captured["profile_id"] = profile_id
        return {"id": profile_id}

    class DummyValidationEngine:
        def __init__(self, profile):
            self.profile = profile

        def validate_document(self, temp_path, document_data):
            return {
                "status": "ok",
                "summary": {"total_issues": 0},
            }

    class DummyDocumentProcessor:
        def __init__(self, temp_path):
            self.temp_path = temp_path

        def extract_data(self):
            return {}

    monkeypatch.setattr(validation_routes, "load_profile", fake_load_profile)
    monkeypatch.setattr(validation_routes, "ValidationEngine", DummyValidationEngine)
    monkeypatch.setattr(validation_routes, "DocumentProcessor", DummyDocumentProcessor)

    response = client.post(
        "/api/validation/check",
        data={"file": (BytesIO(b"fake-docx"), "test.docx")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert captured["profile_id"] == "bgpu_2023"
