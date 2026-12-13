"""Tests d'intégration — exploitations, parcelles, cycles, calendrier, import CSV."""

from __future__ import annotations

import io
from datetime import date, timedelta

import pytest


def test_create_and_list_farms(client, auth_headers):
    headers = auth_headers("operator")
    created = client.post("/api/v1/farms", headers=headers, json={"name": "Ferme Alpha", "region": "ZOU"})
    assert created.status_code == 201
    assert created.json()["country_code"] == "BJ"
    assert created.json()["plot_count"] == 0

    listing = client.get("/api/v1/farms", headers=headers).json()
    assert listing["total"] == 1
    assert listing["pages"] == 1
    assert listing["items"][0]["name"] == "Ferme Alpha"


def test_duplicate_farm_name_conflict(client, auth_headers):
    headers = auth_headers("operator")
    payload = {"name": "Ferme Doublon", "region": "ZOU"}
    assert client.post("/api/v1/farms", headers=headers, json=payload).status_code == 201
    dup = client.post("/api/v1/farms", headers=headers, json=payload)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"


@pytest.mark.parametrize(
    "payload,field",
    [
        ({"name": "  ", "region": "ZOU"}, "name"),
        ({"name": "X", "region": ""}, "region"),
        ({"name": "X", "region": "ZOU", "country_code": "BENIN"}, "country_code"),
    ],
)
def test_farm_validation_errors(client, auth_headers, payload, field):
    headers = auth_headers("operator")
    resp = client.post("/api/v1/farms", headers=headers, json=payload)
    assert resp.status_code == 422
    assert any(d["field"] == field for d in resp.json()["error"]["details"])


def test_create_plot_with_cycle(client, farm_and_plot):
    plot = farm_and_plot["plot"]
    assert plot["area_ha"] == 2.5
    assert plot["active_cycle"]["crop_code"] == "maize"
    assert plot["latitude"] == 7.0 and plot["longitude"] == 2.0


@pytest.mark.parametrize(
    "override,field",
    [
        ({"area_ha": 0}, "area_ha"),
        ({"area_ha": -3}, "area_ha"),
        ({"latitude": 91}, "latitude"),
        ({"longitude": -181}, "longitude"),
    ],
)
def test_plot_validation_enforced_server_side(client, auth_headers, override, field):
    headers = auth_headers("operator")
    farm = client.post("/api/v1/farms", headers=headers, json={"name": "Ferme V", "region": "ZOU"}).json()
    payload = {
        "farm_id": farm["id"],
        "name": "Parcelle V",
        "area_ha": 1.0,
        "latitude": 6.5,
        "longitude": 2.3,
    } | override
    resp = client.post("/api/v1/plots", headers=headers, json=payload)
    assert resp.status_code == 422
    assert any(d["field"] == field for d in resp.json()["error"]["details"])


def test_duplicate_plot_name_in_same_farm(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    farm_id = farm_and_plot["farm"]["id"]
    resp = client.post(
        "/api/v1/plots",
        headers=headers,
        json={
            "farm_id": farm_id,
            "name": "Parcelle Test",
            "area_ha": 1.0,
            "latitude": 6.5,
            "longitude": 2.3,
        },
    )
    assert resp.status_code == 409


def test_cycle_dates_must_be_ordered(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    resp = client.post(
        f"/api/v1/plots/{farm_and_plot['plot']['id']}/cycles",
        headers=headers,
        json={
            "crop_code": "rice",
            "planting_date": "2026-05-01",
            "expected_harvest_date": "2026-01-01",
        },
    )
    assert resp.status_code == 422
    messages = " ".join(d["message"] for d in resp.json()["error"]["details"]).lower()
    assert "récolte" in messages


def test_plot_filters_and_pagination(client, auth_headers):
    headers = auth_headers("operator")
    farm = client.post(
        "/api/v1/farms", headers=headers, json={"name": "Ferme Filtres", "region": "ATACORA"}
    ).json()
    for i in range(5):
        client.post(
            "/api/v1/plots",
            headers=headers,
            json={
                "farm_id": farm["id"],
                "name": f"Parcelle {i}",
                "area_ha": 1 + i,
                "latitude": 10.0 + i / 100,
                "longitude": 1.4,
                "irrigation_type": "drip" if i % 2 else "rain_fed",
                "cycle": {
                    "crop_code": "rice" if i < 3 else "cotton",
                    "planting_date": (date.today() - timedelta(days=20)).isoformat(),
                },
            },
        )

    page1 = client.get("/api/v1/plots?page=1&page_size=2", headers=headers).json()
    assert page1["total"] == 5 and page1["pages"] == 3 and len(page1["items"]) == 2

    rice = client.get("/api/v1/plots?crop_code=rice", headers=headers).json()
    assert rice["total"] == 3

    drip = client.get("/api/v1/plots?irrigation_type=drip", headers=headers).json()
    assert drip["total"] == 2

    by_region = client.get("/api/v1/plots?region=atacora", headers=headers).json()
    assert by_region["total"] == 5

    search = client.get("/api/v1/plots?search=Parcelle 3", headers=headers).json()
    assert search["total"] == 1


def test_calendar_endpoint_exposes_stages_and_warnings(client, farm_and_plot, db):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    from agrosignal.models import CalendarProfile

    db.add(
        CalendarProfile(
            crop_code="maize",
            crop_label="Maïs",
            region_code="ZOU",
            stages_json=[
                {"code": "levee", "label": "Levée", "start_day": 0, "end_day": 10},
                {"code": "vegetatif", "label": "Croissance", "start_day": 11, "end_day": 45},
                {"code": "floraison", "label": "Floraison", "start_day": 46, "end_day": 65},
                {"code": "maturite", "label": "Maturité", "start_day": 66, "end_day": 100},
            ],
            thresholds_json={"rain_mm_14d_min": 20.0},
            source_note="Calendrier indicatif de test — à valider localement par un professionnel.",
            version="1.0.0",
        )
    )
    db.commit()
    resp = client.get(f"/api/v1/plots/{plot_id}/calendar", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["profile"]["crop_code"] == "maize"
    assert len(body["profile"]["stages_json"]) >= 3
    assert body["day_of_cycle"] == 40
    assert body["current_stage"]["label"]
    assert any("valider" in w.lower() for w in body["warnings"])
    assert "à valider localement" in body["profile"]["source_note"].lower()


def test_update_plot_and_404(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    plot_id = farm_and_plot["plot"]["id"]
    resp = client.patch(
        f"/api/v1/plots/{plot_id}", headers=headers, json={"area_ha": 4.25, "soil_type": "argileux"}
    )
    assert resp.status_code == 200
    assert resp.json()["area_ha"] == 4.25
    assert resp.json()["soil_type"] == "argileux"

    missing = client.get("/api/v1/plots/00000000-0000-0000-0000-000000000000", headers=headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"


def test_csv_import_creates_plots_and_reports_errors(client, auth_headers):
    headers = auth_headers("operator")
    client.post("/api/v1/farms", headers=headers, json={"name": "Ferme Import", "region": "ZOU"})

    content = (
        "farm_name;plot_name;area_ha;latitude;longitude;soil_type;irrigation_type;"
        "crop_code;variety;planting_date;expected_harvest_date;growth_stage\n"
        "Ferme Import;Import 1;1.5;7.1;2.1;limoneux;drip;maize;Test;2026-11-01;2027-02-01;Levée\n"
        "Ferme Import;Import 2;2.0;7.2;2.2;argileux;rain_fed;rice;Test;2026-10-15;;Tallage\n"
        "Ferme Inconnue;Import 3;1.0;7.3;2.3;;;;;;;\n"
    )
    files = {"file": ("parcelles.csv", io.BytesIO(content.encode("utf-8")), "text/csv")}
    resp = client.post("/api/v1/plots/import", headers=headers, files=files)
    assert resp.status_code == 200
    body = resp.json()
    assert body["created"] == 2
    assert body["errors"] == 1
    assert body["rows"][-1]["status"] == "error"
    assert "introuvable" in body["rows"][-1]["message"]


def test_csv_import_rejects_wrong_extension_and_missing_columns(client, auth_headers):
    headers = auth_headers("operator")
    bad_ext = client.post(
        "/api/v1/plots/import",
        headers=headers,
        files={"file": ("data.txt", io.BytesIO(b"a;b"), "text/plain")},
    )
    assert bad_ext.status_code == 415

    missing_cols = client.post(
        "/api/v1/plots/import",
        headers=headers,
        files={"file": ("x.csv", io.BytesIO(b"farm_name;plot_name\nA;B\n"), "text/csv")},
    )
    assert missing_cols.status_code == 422
    assert missing_cols.json()["error"]["code"] == "VALIDATION_ERROR"
