"""Tests for SportAPI.ai integration and User Profile API Key initialization."""

from app.providers.mock_provider import get_football_provider, resolve_football_provider
from app.providers.sportapi_provider import SportApiProvider
from app.providers.mock_provider import MockFootballDataProvider


def test_register_with_api_keys(client):
    """User can initialize their API keys during account registration."""
    response = client.post(
        "/api/auth/register",
        json={
            "email": "keymaster@clubpost.dev",
            "password": "securepassword123",
            "sportapi_key": "sk_live_998877665544",
            "gemini_api_key": "AIzaSySecretGeminiKey",
            "football_data_key": "fd_token_123",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "keymaster@clubpost.dev"
    assert data["has_sportapi_key"] is True
    assert data["has_gemini_key"] is True
    assert data["has_football_data_key"] is True
    # Ensure raw secret keys are not exposed in response
    assert "sk_live_" not in str(data)
    assert "AIzaSy" not in str(data)


def test_update_profile_api_keys(client):
    """User can update their API keys via PATCH /api/auth/profile."""
    client.post(
        "/api/auth/register",
        json={"email": "updater@clubpost.dev", "password": "password123"},
    )
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "updater@clubpost.dev", "password": "password123"},
    )
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Initial state: no keys
    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["has_sportapi_key"] is False

    # Update with SportAPI and Gemini keys
    patch_resp = client.patch(
        "/api/auth/profile",
        json={
            "sportapi_key": "sk_live_fresh_key_12345",
            "gemini_api_key": "AIzaSyUpdatedKey",
        },
        headers=headers,
    )
    assert patch_resp.status_code == 200
    patch_data = patch_resp.json()
    assert patch_data["has_sportapi_key"] is True
    assert patch_data["has_gemini_key"] is True
    assert patch_data["has_football_data_key"] is False


def test_provider_resolution_with_user_keys():
    """Verify resolver selects SportApiProvider when user has sk_live key."""
    class DummyUser:
        sportapi_key = "sk_live_user_test"
        football_data_key = None

    prov = get_football_provider(user=DummyUser())
    assert isinstance(prov, SportApiProvider)
    assert prov.provider_name == "sportapi"


def test_provider_resolution_dummy_fallback():
    """Verify resolver ignores placeholder keys and safely falls back to mock."""
    class DummyUser:
        sportapi_key = "your_api_sports_key"
        football_data_key = "your_football_data_key"

    prov = get_football_provider(user=DummyUser())
    assert isinstance(prov, MockFootballDataProvider)
    assert prov.provider_name == "mock"


def test_sportapi_provider_slug_and_search(monkeypatch):
    """SportApiProvider properly generates slugs and handles live team lookup without synthetic fallback."""
    prov = SportApiProvider(api_key="sk_live_dummy")
    assert prov._to_slug("FC Barcelona") == "barcelona"
    assert prov._to_slug("Southampton FC") == "southampton"
    assert prov._to_slug("Real Madrid CF") == "real-madrid"

    # When live API returns a team
    monkeypatch.setattr(
        prov,
        "_get",
        lambda endpoint, params=None: (
            {"team": {"id": 123, "name": "Southampton FC", "short_name": "Southampton", "country": "England"}},
            {},
        )
        if "southampton" in endpoint
        else (None, {}),
    )

    results = prov.search_teams("Southampton")
    assert len(results) == 1
    assert results[0].name == "Southampton FC"
    assert results[0].id == "123"

    # When live API returns 404 / no team, zero synthetic clubs are returned
    unknown_results = prov.search_teams("NonExistentClubXYZ")
    assert unknown_results == []
