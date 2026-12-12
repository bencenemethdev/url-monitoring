from dataclasses import replace
from datetime import datetime, timedelta, timezone

import httpx

from app.checker import run_due_checks


def create_monitor(client, auth_headers, url="https://status.example.test"):
    response = client.post(
        "/monitors",
        headers=auth_headers,
        json={"name": "Status page", "url": url, "interval_seconds": 30},
    )
    assert response.status_code == 201
    return response.json()


def test_monitor_flow_records_failure_recovery_and_slo(
    client, auth_headers, monkeypatch
):
    monitor_data = create_monitor(client, auth_headers)
    outcomes = iter((503, 200))

    def respond(request):
        return httpx.Response(next(outcomes), request=request)

    monkeypatch.setattr("app.checker._assert_public_destination", lambda url: None)

    def transport_factory():
        return httpx.MockTransport(respond)

    now = datetime.now(timezone.utc)
    session_factory = client.app.state.session_factory

    assert (
        run_due_checks(
            session_factory,
            0.1,
            checked_at=now,
            transport_factory=transport_factory,
        )
        == 1
    )
    assert (
        run_due_checks(
            session_factory,
            0.1,
            checked_at=now + timedelta(seconds=10),
            transport_factory=transport_factory,
        )
        == 0
    )
    assert (
        run_due_checks(
            session_factory,
            0.1,
            checked_at=now + timedelta(seconds=30),
            transport_factory=transport_factory,
        )
        == 1
    )

    history = client.get(f"/monitors/{monitor_data['id']}/checks", headers=auth_headers)
    assert history.status_code == 200
    assert [item["success"] for item in history.json()] == [True, False]
    assert [item["status_code"] for item in history.json()] == [200, 503]

    slo = client.get(
        f"/monitors/{monitor_data['id']}/slo?window_hours=24",
        headers=auth_headers,
    )
    assert slo.status_code == 200
    assert slo.json()["check_count"] == 2
    assert slo.json()["successful_checks"] == 1
    assert slo.json()["availability_percent"] == 50.0
    assert slo.json()["within_target"] is False


def test_api_key_is_required_for_monitor_data(client):
    response = client.get("/monitors")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_monitor_rejects_local_and_credentialed_urls(client, auth_headers):
    local = client.post(
        "/monitors",
        headers=auth_headers,
        json={"name": "Local", "url": "http://127.0.0.1:8000"},
    )
    credentialed = client.post(
        "/monitors",
        headers=auth_headers,
        json={"name": "Credentialed", "url": "https://user:pass@example.com"},
    )

    assert local.status_code == 422
    assert credentialed.status_code == 422


def test_monitor_interval_respects_cloud_scheduler_minimum(client, auth_headers):
    client.app.state.settings = replace(
        client.app.state.settings, minimum_monitor_interval_seconds=1800
    )

    response = client.post(
        "/monitors",
        headers=auth_headers,
        json={
            "name": "Too frequent",
            "url": "https://status.example.test",
            "interval_seconds": 300,
        },
    )

    assert response.status_code == 422


def test_patch_rejects_null_for_required_monitor_fields(client, auth_headers):
    monitor_data = create_monitor(client, auth_headers)

    response = client.patch(
        f"/monitors/{monitor_data['id']}",
        headers=auth_headers,
        json={"name": None},
    )

    assert response.status_code == 422
    current = client.get(f"/monitors/{monitor_data['id']}", headers=auth_headers)
    assert current.json()["name"] == "Status page"


def test_slo_is_empty_before_any_checks(client, auth_headers):
    monitor_data = create_monitor(client, auth_headers)

    response = client.get(f"/monitors/{monitor_data['id']}/slo", headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["availability_percent"] is None
    assert response.json()["within_target"] is None


def test_metrics_use_persisted_check_results(client, auth_headers, monkeypatch):
    monitor_data = create_monitor(client, auth_headers)
    monkeypatch.setattr("app.checker._assert_public_destination", lambda url: None)

    def transport_factory():
        return httpx.MockTransport(lambda request: httpx.Response(200, request=request))

    run_due_checks(
        client.app.state.session_factory,
        0.1,
        transport_factory=transport_factory,
    )

    response = client.get("/metrics")

    assert response.status_code == 200
    assert (
        f'uptime_availability_ratio{{monitor_id="{monitor_data["id"]}"}} 1.0'
        in response.text
    )
