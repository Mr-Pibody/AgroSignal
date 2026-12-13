"""Tests d'intégration — alertes : déclenchement, explication, idempotence, acquittement."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


def _refresh(client, headers, plot_id):
    resp = client.post(f"/api/v1/alerts/plots/{plot_id}/refresh", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_refresh_triggers_rules_on_known_weather(client, farm_and_plot):
    """Le faux fournisseur produit 13 jours secs + 54 mm prévus : deux règles doivent tirer."""
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    body = _refresh(client, headers, plot_id)
    codes = {a["rule_code"] for a in body["alerts"]}
    assert "DRY_SPELL" in codes
    assert "RAIN_HEAVY_FORECAST_72H" in codes
    assert body["total_open"] >= 2


def test_alert_exposes_rule_evidence_window_and_checks(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    body = _refresh(client, headers, farm_and_plot["plot"]["id"])
    alert = next(a for a in body["alerts"] if a["rule_code"] == "DRY_SPELL")
    assert alert["rule_version"] == "1.0.0"
    assert alert["evidence_json"]["rule"] == "DRY_SPELL"
    assert alert["evidence_json"]["value_days"] >= 10
    assert alert["window_start"] <= alert["window_end"]
    assert alert["explanation"]
    assert alert["suggested_checks"]
    assert alert["severity"] in {"low", "medium", "high"}
    assert alert["status"] == "open"


def test_refresh_is_idempotent(client, farm_and_plot):
    """Deux rafraîchissements successifs ne créent pas de doublons."""
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    first = _refresh(client, headers, plot_id)
    second = _refresh(client, headers, plot_id)
    assert sorted(a["id"] for a in first["alerts"]) == sorted(a["id"] for a in second["alerts"])
    listed = client.get(f"/api/v1/alerts?plot_id={plot_id}", headers=headers).json()
    assert listed["total"] == len(first["alerts"])


def test_acknowledge_then_close_requires_note(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    body = _refresh(client, headers, farm_and_plot["plot"]["id"])
    alert_id = body["alerts"][0]["id"]

    ack = client.patch(
        f"/api/v1/alerts/{alert_id}",
        headers=headers,
        json={"status": "acknowledged", "resolution_note": "Visite prévue"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"
    assert ack.json()["acknowledged_at"]

    without_note = client.patch(f"/api/v1/alerts/{alert_id}", headers=headers, json={"status": "closed"})
    assert without_note.status_code == 422
    assert without_note.json()["error"]["code"] == "VALIDATION_ERROR"

    closed = client.patch(
        f"/api/v1/alerts/{alert_id}",
        headers=headers,
        json={"status": "closed", "resolution_note": "Vérifié sur place, sans suite."},
    )
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"
    assert closed.json()["closed_at"]


def test_closed_alert_stays_in_history_after_refresh(client, farm_and_plot):
    """Le rafraîchissement met à jour l'alerte mais ne la réouvre pas."""
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    body = _refresh(client, headers, plot_id)
    alert_id = body["alerts"][0]["id"]
    client.patch(
        f"/api/v1/alerts/{alert_id}",
        headers=headers,
        json={"status": "closed", "resolution_note": "Traité."},
    )

    _refresh(client, headers, plot_id)
    history = client.get("/api/v1/alerts?status=closed", headers=headers).json()
    assert history["total"] == 1
    assert history["items"][0]["id"] == alert_id


def test_cannot_reopen_closed_alert(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    body = _refresh(client, headers, farm_and_plot["plot"]["id"])
    alert_id = body["alerts"][0]["id"]
    client.patch(
        f"/api/v1/alerts/{alert_id}",
        headers=headers,
        json={"status": "closed", "resolution_note": "Fermé"},
    )
    reopen = client.patch(f"/api/v1/alerts/{alert_id}", headers=headers, json={"status": "open"})
    assert reopen.status_code == 409


def test_observation_alert_rule_from_field_journal(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    client.post(
        f"/api/v1/plots/{plot_id}/observations",
        headers=headers,
        json={
            "observation_type": "pest_symptom",
            "observed_at": (datetime.now(UTC) - timedelta(hours=5)).isoformat(),
            "value": {"text": "Feuilles perforées sur 4 plants"},
            "notes": "À confirmer",
        },
    )
    body = _refresh(client, headers, plot_id)
    codes = {a["rule_code"] for a in body["alerts"]}
    assert "OBSERVATION_NEEDS_CHECK" in codes


def test_reader_cannot_change_alert_status(client, auth_headers, farm_and_plot):
    operator_headers = farm_and_plot["headers"]
    body = _refresh(client, operator_headers, farm_and_plot["plot"]["id"])
    alert_id = body["alerts"][0]["id"]
    reader_headers = auth_headers("reader")
    resp = client.patch(f"/api/v1/alerts/{alert_id}", headers=reader_headers, json={"status": "acknowledged"})
    assert resp.status_code == 403


def test_alert_filters_and_rules_catalogue(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    _refresh(client, headers, plot_id)

    dry = client.get("/api/v1/alerts?rule_code=DRY_SPELL", headers=headers).json()
    assert dry["total"] == 1

    high = client.get("/api/v1/alerts?severity=high", headers=headers).json()
    assert all(a["severity"] == "high" for a in high["items"])

    rules = client.get("/api/v1/alerts/rules", headers=headers).json()
    assert len(rules) == 6
    assert all(r["formula"] and r["version"] for r in rules)

    counts = client.get("/api/v1/alerts/summary/counts", headers=headers).json()
    assert counts["by_status"]["open"] >= 1


def test_alert_of_other_operator_not_accessible(client, auth_headers, farm_and_plot):
    headers = farm_and_plot["headers"]
    body = _refresh(client, headers, farm_and_plot["plot"]["id"])
    alert_id = body["alerts"][0]["id"]
    other = auth_headers("operator")
    assert client.get(f"/api/v1/alerts/{alert_id}", headers=other).status_code == 404
