"""Tests for Dedicated News Sources and Global Deep AI Scout."""

from tests.test_workspaces import get_token


def test_list_and_discover_sources(client):
    token = get_token(client, "sources_test@clubpost.dev")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create workspace
    ws_resp = client.post("/api/workspaces", json={"workspace_name": "Sunderland Fan Page"}, headers=headers)
    assert ws_resp.status_code == 201
    ws_id = ws_resp.json()["id"]

    # 2. Get sources (triggers auto-discovery)
    sources_resp = client.get(f"/api/workspaces/{ws_id}/sources", headers=headers)
    assert sources_resp.status_code == 200
    sources = sources_resp.json()
    assert len(sources) >= 1
    assert any("Official" in s["source_name"] or "Transfer" in s["source_name"] for s in sources)


def test_add_and_toggle_and_delete_custom_source(client):
    token = get_token(client, "custom_sources@clubpost.dev")
    headers = {"Authorization": f"Bearer {token}"}

    ws_resp = client.post("/api/workspaces", json={"workspace_name": "Leeds United Central"}, headers=headers)
    ws_id = ws_resp.json()["id"]

    # 1. Add custom source
    create_resp = client.post(
        f"/api/workspaces/{ws_id}/sources",
        json={
            "source_name": "Yorkshire Evening Post Leeds",
            "source_url": "https://www.yorkshireeveningpost.co.uk/sport/football/leeds-united/rss",
            "source_type": "press",
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    source = create_resp.json()
    source_id = source["id"]
    assert source["is_active"] is True

    # 2. Toggle source inactive
    toggle_resp = client.patch(f"/api/workspaces/{ws_id}/sources/{source_id}/toggle", headers=headers)
    assert toggle_resp.status_code == 200
    assert toggle_resp.json()["is_active"] is False

    # 3. Delete source
    del_resp = client.delete(f"/api/workspaces/{ws_id}/sources/{source_id}", headers=headers)
    assert del_resp.status_code == 204

    # Second delete returns 404
    del404 = client.delete(f"/api/workspaces/{ws_id}/sources/{source_id}", headers=headers)
    assert del404.status_code == 404


def test_deep_scout_cooldown_enforcement(client):
    token = get_token(client, "deep_scout_user@clubpost.dev")
    headers = {"Authorization": f"Bearer {token}"}

    ws_resp = client.post("/api/workspaces", json={"workspace_name": "Everton Hub"}, headers=headers)
    ws_id = ws_resp.json()["id"]

    # First Deep Scout run (forced to ensure first run succeeds regardless of initial state)
    scout1_resp = client.post(f"/api/workspaces/{ws_id}/news/deep-scout?force=true", headers=headers)
    assert scout1_resp.status_code == 200
    data1 = scout1_resp.json()
    assert data1["success"] is True

    # Immediate second Deep Scout run without force -> must trigger cooldown
    scout2_resp = client.post(f"/api/workspaces/{ws_id}/news/deep-scout?force=false", headers=headers)
    assert scout2_resp.status_code == 200
    data2 = scout2_resp.json()
    assert data2["success"] is False
    assert data2["cooldown_seconds_remaining"] > 0
    assert "cooldown" in data2["message"].lower()
