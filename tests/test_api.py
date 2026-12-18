from sqlalchemy.orm import Session

from uptime_api.models import CheckResult

WEBSITE = {"name": "website", "kind": "http", "address": "https://example.test/"}


def test_health_and_readiness(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}


def test_target_lifecycle(client):
    created = client.post("/targets", json=WEBSITE)
    assert created.status_code == 201
    target_id = created.json()["id"]

    assert [t["name"] for t in client.get("/targets").json()] == ["website"]

    assert client.delete(f"/targets/{target_id}").status_code == 204
    assert client.get("/targets").json() == []


def test_duplicate_target_name_is_rejected(client):
    client.post("/targets", json=WEBSITE)

    response = client.post("/targets", json=WEBSITE)

    assert response.status_code == 409


def test_unknown_check_kind_is_rejected(client):
    response = client.post("/targets", json={**WEBSITE, "kind": "ping"})

    assert response.status_code == 422


def test_deleting_unknown_target_returns_404(client):
    assert client.delete("/targets/999").status_code == 404


def test_status_shows_latest_result_per_target(client, clean_engine):
    website_id = client.post("/targets", json=WEBSITE).json()["id"]
    client.post("/targets", json={"name": "db", "kind": "tcp", "address": "10.0.0.5:5432"})
    with Session(clean_engine) as session:
        session.add(
            CheckResult(target_id=website_id, is_up=False, latency_ms=None, error="HTTP 502")
        )
        session.add(CheckResult(target_id=website_id, is_up=True, latency_ms=41.5, error=None))
        session.commit()

    statuses = {s["target"]["name"]: s["last_result"] for s in client.get("/status").json()}

    assert statuses["website"]["is_up"] is True
    assert statuses["website"]["latency_ms"] == 41.5
    assert statuses["db"] is None


def test_results_are_newest_first_and_limited(client, clean_engine):
    website_id = client.post("/targets", json=WEBSITE).json()["id"]
    with Session(clean_engine) as session:
        for latency in (10.0, 20.0, 30.0):
            session.add(CheckResult(target_id=website_id, is_up=True, latency_ms=latency))
        session.commit()

    results = client.get(f"/targets/{website_id}/results", params={"limit": 2}).json()

    assert [r["latency_ms"] for r in results] == [30.0, 20.0]


def test_results_for_unknown_target_return_404(client):
    assert client.get("/targets/999/results").status_code == 404


def test_metrics_endpoint_counts_requests(client):
    client.get("/healthz")

    body = client.get("/metrics").text

    assert 'uptime_api_requests_total{method="GET",route="/healthz",status="200"}' in body
