"""母仓冒烟：元信息、种子、封存结批与发运门禁。"""
from __future__ import annotations

import os
import tempfile

import pytest
from fastapi.testclient import TestClient

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["TANNBARK_DB"] = _tmp.name

from app import app  # noqa: E402
from backend.store import bootstrap  # noqa: E402


@pytest.fixture(scope="module")
def client():
    bootstrap()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, user: str = "tanner", password: str = "bark-demo") -> dict:
    r = client.post("/api/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"X-Token": r.json()["token"]}


def test_meta_and_seed(client):
    r = client.get("/api/meta")
    assert r.status_code == 200
    body = r.json()
    assert body["port"] == 13240
    assert body["stats"]["hide_lots"] >= 1
    assert body["stats"]["sealed_recipes"] >= 1


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["pools"] >= 1


def test_formal_close_requires_sealed_recipe(client):
    h = _login(client)
    r = client.post(
        "/api/tan/batches/2/close",
        headers=h,
        json={"mode": "formal"},
    )
    assert r.status_code == 400
    assert "封存" in r.json()["error"]


def test_cut_without_pass_gauge(client):
    h = _login(client)
    r = client.post(
        "/api/cut/orders",
        headers=h,
        json={
            "order_code": "CUT-FAIL-TEST",
            "bin_id": 1,
            "gauge_id": 2,
            "sample_m2": 1.0,
            "ship_to": "测试",
        },
    )
    assert r.status_code == 400
    assert "厚度" in r.json()["error"]


def test_viewer_cannot_lock(client):
    h = _login(client, "viewer", "bark-demo")
    r = client.post("/api/hides/lots/2/lock", headers=h)
    assert r.status_code == 401


def test_stubs(client):
    h = _login(client)
    r = client.get("/api/stubs/ph", headers=h)
    assert r.status_code == 200
    assert r.json()["live"]["stub"] is True