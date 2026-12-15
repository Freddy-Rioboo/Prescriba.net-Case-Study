"""End-to-end Sandbox & Recruiter Demo flow tests (Health, Robots, 1-Click Login, Portal, Reset)."""
from __future__ import annotations

from app.demo_seed.seeder import DEMO_PORTAL_TOKEN


def test_health_and_robots_endpoints(client):
    health = client.get("/health")
    assert health.status_code == 200
    payload = health.get_json()
    assert payload["status"] == "ok"
    assert payload["encryption"] == "AES-256-GCM"

    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert b"Disallow: /" in robots.data


def test_all_four_one_click_demo_roles(client):
    for role_key in ("pediatrics", "optometry", "perinatology", "assistant"):
        resp = client.post(f"/demo-login/{role_key}", follow_redirects=True)
        assert resp.status_code == 200
        assert b"Prescriba" in resp.data
        client.post("/logout", follow_redirects=True)


def test_patient_portal_token_login_flow(client):
    resp = client.post(
        "/patient-portal/login",
        data={"first_name": "Lucas", "token": DEMO_PORTAL_TOKEN},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Lucas Campos Demo" in resp.data


def test_waiting_room_and_sandbox_outbox(client):
    client.post("/demo-login/pediatrics", follow_redirects=True)
    wr = client.get("/waiting-room/")
    assert wr.status_code == 200
    assert b"Valeria" in wr.data

    outbox = client.get("/sandbox/outbox")
    assert outbox.status_code == 200
    assert DEMO_PORTAL_TOKEN.encode() in outbox.data
