"""Tests d'intégration — authentification, jetons et autorisations."""

from __future__ import annotations

from tests.conftest import PASSWORD


def test_health_and_ready(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"]["ok"] is True


def test_login_success_returns_token_and_user(client, make_user):
    user = make_user("admin")
    resp = client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["user"]["email"] == user.email
    assert "password" not in str(body).lower() or "password_hash" not in str(body).lower()


def test_login_wrong_password(client, make_user):
    user = make_user()
    resp = client.post("/api/v1/auth/login", json={"email": user.email, "password": "mauvais"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_login_unknown_email_gives_same_error(client):
    resp = client.post("/api/v1/auth/login", json={"email": "inconnu@test.local", "password": "peu-importe"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_login_rate_limited(client, make_user):
    user = make_user()
    codes = []
    for _ in range(12):
        codes.append(
            client.post("/api/v1/auth/login", json={"email": user.email, "password": "faux"}).status_code
        )
    assert 429 in codes


def test_me_requires_token(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_with_token(client, auth_headers):
    headers = auth_headers("reader")
    resp = client.get("/api/v1/auth/me", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["role"] == "reader"


def test_invalid_token_rejected(client):
    resp = client.get("/api/v1/farms", headers={"Authorization": "Bearer not-a-token"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"


def test_error_envelope_shape(client):
    resp = client.get("/api/v1/farms")
    body = resp.json()
    assert set(body["error"]) == {"code", "message", "details", "request_id"}
    assert body["error"]["request_id"]


def test_request_id_is_propagated(client):
    resp = client.get("/health", headers={"X-Request-ID": "abc-123"})
    assert resp.headers["X-Request-ID"] == "abc-123"


def test_reader_cannot_write(client, auth_headers):
    headers = auth_headers("reader")
    resp = client.post("/api/v1/farms", headers=headers, json={"name": "F", "region": "ZOU"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


def test_operator_cannot_delete(client, farm_and_plot):
    headers = farm_and_plot["headers"]
    resp = client.delete(f"/api/v1/plots/{farm_and_plot['plot']['id']}", headers=headers)
    assert resp.status_code == 403


def test_admin_can_delete(client, auth_headers, make_user):
    admin_headers = auth_headers("admin")
    farm = client.post(
        "/api/v1/farms", headers=admin_headers, json={"name": "Ferme Admin", "region": "ZOU"}
    ).json()
    plot = client.post(
        "/api/v1/plots",
        headers=admin_headers,
        json={
            "farm_id": farm["id"],
            "name": "Parcelle Admin",
            "area_ha": 1.0,
            "latitude": 6.5,
            "longitude": 2.3,
        },
    ).json()
    assert client.delete(f"/api/v1/plots/{plot['id']}", headers=admin_headers).status_code == 200
    assert client.delete(f"/api/v1/farms/{farm['id']}", headers=admin_headers).status_code == 200


def test_operator_cannot_see_other_operators_data(client, auth_headers, farm_and_plot):
    """Isolation multi-exploitations : un opérateur ne voit pas les parcelles d'un autre."""
    other_headers = auth_headers("operator")
    plot_id = farm_and_plot["plot"]["id"]
    assert client.get(f"/api/v1/plots/{plot_id}", headers=other_headers).status_code == 403
    listed = client.get("/api/v1/plots", headers=other_headers).json()
    assert listed["total"] == 0
