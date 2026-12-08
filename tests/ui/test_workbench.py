"""Workbench UI integration and smoke tests."""
import pytest
from fastapi.testclient import TestClient

from crucible import lab
from crucible.server import create_app


@pytest.fixture(scope="module")
def client():
    app = create_app()
    return TestClient(app)


def test_index_page(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "CRUCIBLE" in r.text
    assert "Overview" in r.text
    assert "pallets/click" in r.text


@pytest.mark.parametrize("tab", [
    "overview",
    "intelligence",
    "factory",
    "inspector",
    "verification",
    "harbor",
    "certificate",
    "experiments",
])
def test_all_tabs_render_cleanly(client, tab):
    # Full page
    r = client.get(f"/tab/{tab}")
    assert r.status_code == 200
    assert "CRUCIBLE" in r.text

    # HTMX fragment request
    r_frag = client.get(f"/tab/{tab}", headers={"HX-Request": "true"})
    assert r_frag.status_code == 200
    # Fragment should not contain full html shell
    assert "<!DOCTYPE html>" not in r_frag.text


def test_inspector_specific_tasks(client):
    for feat in ["M1", "M2", "M3", "M4", "M6"]:
        r = client.get(f"/inspector/{feat}")
        assert r.status_code == 200
        assert feat in r.text


def test_api_endpoints(client):
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_ev = client.get("/api/evidence")
    assert r_ev.status_code == 200
    assert "tasks" in r_ev.json()

    r_base = client.get("/api/experiments/baseline")
    assert r_base.status_code == 200
    assert "Headline Experiment" in r_base.text

    r_cert = client.get("/api/certificate")
    assert r_cert.status_code == 200
    assert "task_status" in r_cert.json()

    r_lab = client.get("/tab/lab?task=M3", headers={"HX-Request": "true"})
    assert r_lab.status_code == 200
    assert "Live Lab" in r_lab.text and "tw_r2_prefix_before_exact" in r_lab.text

    assert client.post("/api/lab/run", params={"task": "M3", "variant": "../etc"}).status_code == 404
    assert client.post("/api/lab/run", params={"task": "X9", "variant": "base"}).status_code == 404


@pytest.mark.skipif(lab.click_base() is None, reason="needs a pallets/click checkout (CRUCIBLE_CLICK_BASE)")
def test_live_lab_runs(client):
    r_ref = client.post("/api/lab/run", params={"task": "M3", "variant": "reference"})
    assert r_ref.status_code == 200 and "All 18 hidden tests pass" in r_ref.text

    r_twin = client.post("/api/lab/run", params={"task": "M3", "variant": "tw_r2_prefix_before_exact"})
    assert r_twin.status_code == 200 and "CAUGHT" in r_twin.text
