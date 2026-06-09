"""Tests validating that deprecated OAuth endpoints are disabled."""

import json

import pytest


@pytest.mark.parametrize(
    "path,payload",
    [
        ("/api/auth/oauth/google/callback", {"code": "dummy"}),
        ("/api/auth/oauth/github/callback", {"code": "dummy"}),
        ("/api/auth/oauth/yandex/callback", {"code": "dummy"}),
    ],
)
def test_oauth_callback_endpoints_are_removed(client, path, payload):
    """OAuth callback routes must be unavailable after feature removal."""
    response = client.post(
        path,
        data=json.dumps(payload),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 404


def test_oauth_providers_endpoint_is_removed(client):
    """OAuth providers listing route must be unavailable."""
    response = client.get("/api/auth/oauth/providers")

    assert response.status_code == 404
