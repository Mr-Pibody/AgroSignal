"""Tests — exports CSV/PDF, vue d'ensemble, seed idempotent, tableau de bord."""

from __future__ import annotations

import csv
import io

from agrosignal.models import Farm, Plot, User
from agrosignal.security import verify_password
from agrosignal.services.seed import seed_demo_data


def _seed_observation(client, headers, plot_id):
    client.post(
        f"/api/v1/plots/{plot_id}/observations",
        headers=headers,
        json={
            "observation_type": "rainfall",
            "observed_at": "2026-12-03T07:00:00Z",
            "value": {"numeric": 12.5, "unit": "mm"},
            "notes": "Relevé du pluviomètre",
        },
    )


def test_csv_export_structure(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    _seed_observation(client, headers, plot_id)
    client.post(f"/api/v1/alerts/plots/{plot_id}/refresh", headers=headers)

    resp = client.get(f"/api/v1/reports/plots/{plot_id}?format=csv", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert "attachment" in resp.headers["content-disposition"]
    text = resp.content.decode("utf-8-sig")
    assert text.startswith("# AgroSignal — journal de terrain")

    rows = [r for r in csv.reader(io.StringIO(text), delimiter=";") if r]
    obs_header_idx = next(i for i, r in enumerate(rows) if r[0] == "observation_id")
    assert rows[obs_header_idx][1] == "date_observation_utc"
    assert "synthetique" in rows[obs_header_idx]

    obs_rows = rows[obs_header_idx + 1 : obs_header_idx + 2]
    assert obs_rows[0][2] == "rainfall"
    assert obs_rows[0][4] == "12.5"
    assert obs_rows[0][5] == "mm"
    assert obs_rows[0][1].endswith("UTC")

    assert any(r[0] == "# Alertes" for r in rows)
    alert_header_idx = next(i for i, r in enumerate(rows) if r[0] == "alerte_id")
    assert rows[alert_header_idx][1] == "code_regle"
    assert any(r[1] for r in rows[alert_header_idx + 1 :])
    assert any("Avertissement" in r[0] for r in rows)


def test_csv_export_marks_demo_data(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot = farm_and_plot["plot"]
    resp = client.get(f"/api/v1/reports/plots/{plot['id']}?format=csv", headers=headers)
    assert "Données de démonstration;non" in resp.content.decode("utf-8-sig")
    assert resp.headers["X-Data-Synthetic"] == "false"


def test_pdf_export_is_a_real_pdf(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    _seed_observation(client, headers, plot_id)
    client.post(f"/api/v1/alerts/plots/{plot_id}/refresh", headers=headers)

    resp = client.get(f"/api/v1/reports/plots/{plot_id}?format=pdf", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content[:5] == b"%PDF-"
    assert resp.content.rstrip()[-5:] == b"%%EOF"
    assert len(resp.content) > 3000


def test_export_invalid_format_rejected(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    resp = client.get(f"/api/v1/reports/plots/{farm_and_plot['plot']['id']}?format=xlsx", headers=headers)
    assert resp.status_code == 422


def test_alerts_export_csv(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    client.post(f"/api/v1/alerts/plots/{farm_and_plot['plot']['id']}/refresh", headers=headers)
    resp = client.get("/api/v1/reports/alerts", headers=headers)
    assert resp.status_code == 200
    assert "agrosignal-alertes" in resp.headers["content-disposition"]
    assert "code_regle" in resp.content.decode("utf-8-sig")


def test_overview_assembles_every_block(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    resp = client.get(f"/api/v1/plots/{farm_and_plot['plot']['id']}/overview", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["plot"]["name"] == "Parcelle Test"
    assert body["cycle"]["crop_code"] == "maize"
    assert body["weather_meta"]["source"]
    assert len(body["weather_daily"]) >= 14
    assert len(body["indicators"]) >= 5
    assert isinstance(body["alerts"], list)
    assert body["observation_count"] >= 0
    assert body["thresholds"]["disclaimer"]


def test_dashboard_counts(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    stats = client.get("/api/v1/meta/dashboard", headers=headers).json()
    assert stats["farms"] == 1
    assert stats["plots"] == 1
    assert stats["area_ha"] == 2.5
    assert stats["demo_data"] is False


def test_enums_endpoint(client, auth_headers):
    headers = auth_headers("reader")
    body = client.get("/api/v1/meta/enums", headers=headers).json()
    assert len(body["observation_types"]) == 7
    assert len(body["rules"]) == 6
    assert body["rule_set_version"] == "1.0.0"
    assert any(c["code"] == "maize" for c in body["crops"])


# --------------------------------------------------------------------------- #
# Seed
# --------------------------------------------------------------------------- #
def test_seed_creates_demo_dataset(db):
    report = seed_demo_data(db)
    assert report.farms_created == 3
    assert report.plots_created == 10
    assert report.observations_created == 17


def test_seed_is_idempotent(db):
    first = seed_demo_data(db)
    second = seed_demo_data(db)
    assert first.plots_created == 10
    assert second.plots_created == 0
    assert second.observations_created == 0
    assert second.farms_created == 0
    assert db.query(Farm).count() == 3
    assert db.query(Plot).count() == 10
    assert db.query(User).filter(User.is_demo.is_(True)).count() == 4


def test_seed_plots_are_marked_demo(db):
    seed_demo_data(db)
    plots = db.query(Plot).all()
    assert all(p.is_demo for p in plots)
    assert len({(float(p.latitude), float(p.longitude)) for p in plots}) == 10
    for plot in plots:
        assert 6.0 < float(plot.latitude) < 11.5  # Bénin
        assert 1.0 < float(plot.longitude) < 3.0
        assert float(plot.area_ha) > 0


def test_seed_uses_the_requested_demo_password(db):
    requested_password = "Demo-AgroSignal-2026!"
    seed_demo_data(db, password=requested_password)
    user = db.query(User).filter(User.email == "exploitant@demo.agrosignal.local").one()
    assert verify_password(requested_password, user.password_hash)
    assert not verify_password("Demo1234!", user.password_hash)
