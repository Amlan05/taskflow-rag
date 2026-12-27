import base64
import threading

import pytest

from jobhunt.db import today
from jobhunt.web import create_app, runs


@pytest.fixture
def client(store):
    store.prepend("jobs", [{"Job ID": "li:1", "Company": "Google", "Job Title": "SDE", "Date Found": today()}])
    return create_app(store=store, password="").test_client()


def test_page_and_assets_load(client):
    page = client.get("/")
    assert page.status_code == 200
    for asset in ("dashboard.css", "dashboard.js"):
        assert f"/static/{asset}".encode() in page.data
        assert client.get(f"/static/{asset}").status_code == 200


def test_data_and_updates(client):
    assert client.get("/api/data/jobs").json[0]["Top Company"] == "Big Tech"
    assert client.post("/api/status", json={"kind": "jobs", "key": "li:1", "status": "Applied"}).json == {"ok": True}
    assert client.post("/api/done", json={"kind": "jobs", "key": "li:1", "done": True}).json == {"ok": True}
    row = client.get("/api/data/jobs").json[0]
    assert row["Status"] == "Applied" and row["Done"] is True
    assert client.post("/api/status", json={"kind": "jobs", "key": "li:1", "status": "Nope"}).status_code == 400
    assert client.get("/api/data/secrets").status_code == 404


def test_password_protects_everything_but_health(store):
    c = create_app(store=store, password="s3cret").test_client()
    for path in ("/", "/api/data/jobs", "/static/dashboard.js"):
        assert c.get(path).status_code == 401
    assert c.get("/healthz").status_code == 200
    token = base64.b64encode(b"me:s3cret").decode()
    assert c.get("/api/data/jobs", headers={"Authorization": f"Basic {token}"}).status_code == 200


def test_only_one_run_at_a_time(client, monkeypatch):
    release = threading.Event()

    def fake_run(what):
        release.wait(5)
        return {"jobs_added": 3}

    monkeypatch.setattr(runs, "run", fake_run)
    assert client.post("/api/run", json={"what": ["jobs"]}).status_code == 200
    assert client.post("/api/run", json={}).status_code == 409
    release.set()
    for _ in range(100):
        state = client.get("/api/run").json
        if not state["running"]:
            break
        threading.Event().wait(0.02)
    assert state["summary"] == {"jobs_added": 3} and state["error"] is None
