"""Tests d'intégration — journal de terrain."""

from __future__ import annotations

from datetime import UTC, datetime


def _obs_payload(**overrides):
    payload = {
        "observation_type": "soil_moisture",
        "observed_at": datetime(2026, 12, 4, 8, 30, tzinfo=UTC).isoformat(),
        "value": {"numeric": 22.5, "unit": "%"},
        "notes": "Sondage manuel à 10 cm",
    }
    payload.update(overrides)
    return payload


def test_create_observation_persists_and_is_attributed(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    resp = client.post(f"/api/v1/plots/{plot_id}/observations", headers=headers, json=_obs_payload())
    assert resp.status_code == 201
    body = resp.json()
    assert body["value_json"]["numeric"] == 22.5
    assert body["observed_at"].endswith("Z")
    assert body["author"]["email"]
    assert body["crop_cycle_id"] == farm_and_plot["plot"]["active_cycle_id"]

    listing = client.get(f"/api/v1/plots/{plot_id}/observations", headers=headers).json()
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == body["id"]


def test_observation_survives_client_restart(client, app, farm_and_plot):
    """La donnée est bien persistée en base, pas en mémoire."""
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    client.post(f"/api/v1/plots/{plot_id}/observations", headers=headers, json=_obs_payload())

    from fastapi.testclient import TestClient

    fresh = TestClient(app)
    listing = fresh.get(f"/api/v1/plots/{plot_id}/observations", headers=headers).json()
    assert listing["total"] == 1


def test_observation_without_timezone_rejected(client, farm_and_plot):
    payload = _obs_payload(observed_at="2026-12-04T08:30:00")
    resp = client.post(
        f"/api/v1/plots/{farm_and_plot['plot']['id']}/observations",
        headers=farm_and_plot["headers"],
        json=payload,
    )
    assert resp.status_code == 422
    assert "fuseau" in " ".join(d["message"] for d in resp.json()["error"]["details"]).lower()


def test_numeric_observation_requires_value(client, farm_and_plot):
    resp = client.post(
        f"/api/v1/plots/{farm_and_plot['plot']['id']}/observations",
        headers=farm_and_plot["headers"],
        json=_obs_payload(value={}),
    )
    assert resp.status_code == 422


def test_pest_symptom_requires_description(client, farm_and_plot):
    resp = client.post(
        f"/api/v1/plots/{farm_and_plot['plot']['id']}/observations",
        headers=farm_and_plot["headers"],
        json=_obs_payload(observation_type="pest_symptom", value={}),
    )
    assert resp.status_code == 422


def test_observation_type_filter_and_pagination(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    client.post(f"/api/v1/plots/{plot_id}/observations", headers=headers, json=_obs_payload())
    client.post(
        f"/api/v1/plots/{plot_id}/observations",
        headers=headers,
        json=_obs_payload(
            observation_type="field_work",
            value={"text": "Désherbage"},
            observed_at="2026-12-03T09:00:00+01:00",
        ),
    )
    soil = client.get(
        f"/api/v1/plots/{plot_id}/observations?observation_type=soil_moisture", headers=headers
    ).json()
    assert soil["total"] == 1

    paged = client.get(f"/api/v1/plots/{plot_id}/observations?page_size=1", headers=headers).json()
    assert paged["pages"] == 2 and len(paged["items"]) == 1


def test_foreign_cycle_rejected(client, auth_headers, farm_and_plot):
    other = auth_headers("operator")
    farm = client.post("/api/v1/farms", headers=other, json={"name": "Autre ferme", "region": "ZOU"}).json()
    other_plot = client.post(
        "/api/v1/plots",
        headers=other,
        json={
            "farm_id": farm["id"],
            "name": "Autre parcelle",
            "area_ha": 1.0,
            "latitude": 7.0,
            "longitude": 2.0,
            "cycle": {"crop_code": "maize", "planting_date": "2026-11-01"},
        },
    ).json()

    resp = client.post(
        f"/api/v1/plots/{farm_and_plot['plot']['id']}/observations",
        headers=farm_and_plot["headers"],
        json=_obs_payload(crop_cycle_id=other_plot["active_cycle_id"]),
    )
    assert resp.status_code == 422


def test_delete_observation_by_author(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    obs = client.post(f"/api/v1/plots/{plot_id}/observations", headers=headers, json=_obs_payload()).json()
    assert (
        client.delete(f"/api/v1/plots/{plot_id}/observations/{obs['id']}", headers=headers).status_code == 200
    )
    assert client.get(f"/api/v1/plots/{plot_id}/observations", headers=headers).json()["total"] == 0
