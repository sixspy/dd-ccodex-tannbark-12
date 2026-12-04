"""失败测乙（对账假绿）：池账页不得把「鼓次挂错邻池」刷成合法假绿。

写口假绿与对账假绿不同构：甲测卡写入，本测卡池账页的对账呈现。
即便旧账里已有绕过写口的错挂行，池账页也必须显式标红「鼓次外键≠本池主键」，
而不是把邻池串号当正常开账显示。夹具仍只认「鼓次挂错邻池」。
"""
from __future__ import annotations

import pytest

from backend import hide_flow
from tests.tb_f12_support import (
    HOME_VAT_ID,
    NEIGHBOR_VAT_ID,
    POOL_NEIGHBOR_ID,
    fixture_drum_hung_on_neighbor_pool,
    fresh_db,
    inject_hung_row,
)


def test_乙_池账对账_错挂行必须标红不得假绿():
    """见红点：现状池账服务无对账口径，错挂行被刷成合法开账。"""
    conn, _ = fresh_db()
    inject_hung_row(conn, batch_code="TAN-F12-乙-错挂")

    ledger = hide_flow.pool_reconcile(conn)

    hit = next(item for item in ledger if item["pool_id"] == POOL_NEIGHBOR_ID)
    # 本池主键指纹同窗对读
    assert hit["vat_id"] == HOME_VAT_ID
    # 种子里 TAN-241120（pool2→vat3）本身即存量错挂，注入后错挂数再加一
    assert hit["mismatch_count"] >= 2
    injected = next(r for r in hit["batches"] if r["batch_code"] == "TAN-F12-乙-错挂")
    assert injected["batch_vat_id"] == NEIGHBOR_VAT_ID
    assert injected["consistent"] is False
    assert injected["issue"]
    # 存量事故指纹同样不得被刷成合法假绿
    seeded = next(r for r in hit["batches"] if r["batch_code"] == "TAN-241120")
    assert seeded["consistent"] is False
    # 本池一致的鼓次必须是绿（不误伤）
    assert all(
        row["consistent"]
        for item in ledger
        for row in item["batches"]
        if row["consistent"] is not False
    )


def test_乙_池账明细_携带鼓次池号一致性字段():
    """池账页单池视图同样要带对账字段，禁止前端只靠角标猜。"""
    conn, _ = fresh_db()
    inject_hung_row(conn, batch_code="TAN-F12-乙-明细")

    detail = hide_flow.pool_detail(conn, POOL_NEIGHBOR_ID)
    assert "reconcile" in detail
    assert detail["reconcile"]["mismatch_count"] >= 2
    bad = [r for r in detail["reconcile"]["batches"] if not r["consistent"]]
    injected = next(r for r in bad if r["batch_code"] == "TAN-F12-乙-明细")
    assert injected["issue"]


def test_乙_正常本池开账_对账为绿():
    """正确链路（鼓次外键=本池主键）在池账页必须是合法绿，不能误伤。"""
    from backend import tan_batch_flow

    conn, _ = fresh_db()
    fx = fixture_drum_hung_on_neighbor_pool()
    tan_batch_flow.open_batch(
        conn,
        fx["user"],
        batch_code="TAN-F12-乙-正道",
        vat_id=fx["home_vat_id"],
        recipe_id=fx["recipe_id"],
        pool_id=fx["pool_id"],
        head_in=fx["head_in"],
    )

    ledger = hide_flow.pool_reconcile(conn)
    hit = next(item for item in ledger if item["pool_id"] == POOL_NEIGHBOR_ID)
    # 存量 TAN-241120 仍红（mismatch_count 不被新正道行洗白）
    assert hit["mismatch_count"] == 1
    row = next(r for r in hit["batches"] if r["batch_code"] == "TAN-F12-乙-正道")
    assert row["consistent"] is True
    assert row["issue"] == ""


def test_乙_对账HTTP端点_登录栈内端到端标红():
    """跨模块联改的端到端断言：登录后 GET /api/pools/reconcile 见错挂红。"""
    from fastapi.testclient import TestClient

    import app as app_module
    from backend import identity

    conn, _ = fresh_db()
    inject_hung_row(conn, batch_code="TAN-F12-乙-http")
    token = identity.login(conn, "tanner", "bark-demo")["token"]

    saved = app_module._conn
    app_module._conn = conn
    try:
        client = TestClient(app_module.app)
        r = client.get("/api/pools/reconcile", headers={"X-Token": token})
        assert r.status_code == 200, r.text
        items = {item["pool_id"]: item for item in r.json()["items"]}
        hit = items[POOL_NEIGHBOR_ID]
        codes = {row["batch_code"]: row for row in hit["batches"]}
        assert codes["TAN-F12-乙-http"]["consistent"] is False
        assert codes["TAN-241120"]["consistent"] is False
        # 未登录须 401（登录栈保持原部署）
        assert client.get("/api/pools/reconcile").status_code == 401
    finally:
        app_module._conn = saved
