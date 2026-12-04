"""争用失败测：互斥名「鼓次挂池闸」，双成须红。

写口假绿（drum_pool）、对账假绿（mirage_pool）与本测不同构：
这里卡的是并发——同一入池单上两笔开账请求并发提交时，闸必须只放一笔。
禁止单点救齐三红：本测只由锁争用服务 + 鼓次编排服务的闸口救绿。
"""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import pytest

from backend import mutex, tan_batch_flow
from tests.tb_f12_support import (
    GATE_KIND,
    fixture_drum_hung_on_neighbor_pool,
    fresh_db,
)


def _concurrent_open(db_path: Path, codes: list[str]) -> list[dict]:
    """两笔并发开账共用同一入池单（鼓次挂池闸的争用对象）。"""
    import time

    from backend import tan_batch_flow

    fx = fixture_drum_hung_on_neighbor_pool()

    def hold_overlap() -> None:
        # 取闸成功后持闸停留，确保第二笔请求在闸仍占时撞上（确定性重叠）
        time.sleep(0.3)

    tan_batch_flow._gate_hold_hook = hold_overlap
    outcomes: list[dict] = []
    lock = threading.Lock()

    def worker(code: str) -> None:
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 8000")
        try:
            row = tan_batch_flow.open_batch(
                conn,
                fx["user"],
                batch_code=code,
                vat_id=fx["home_vat_id"],
                recipe_id=fx["recipe_id"],
                pool_id=fx["pool_id"],
                head_in=fx["head_in"],
            )
            with lock:
                outcomes.append({"code": code, "ok": True, "row": row})
        except Exception as exc:  # noqa: BLE001 - 并发下任何拒绝都须被计数
            with lock:
                outcomes.append({"code": code, "ok": False, "err": type(exc).__name__})
        finally:
            conn.close()

    try:
        threads = [threading.Thread(target=worker, args=(c,)) for c in codes]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    finally:
        tan_batch_flow._gate_hold_hook = None
    return outcomes


def test_争用_鼓次挂池闸_双成须红(tmp_path):
    """见红点：无闸时两笔并发开账双双落库（双成），闸上线后只准一成。"""
    db_path = Path(tmp_path) / "race.db"
    from backend import store

    conn = store.connect(db_path)
    store.bootstrap(conn)
    conn.close()

    outcomes = _concurrent_open(db_path, ["TAN-F12-竞-甲", "TAN-F12-竞-乙"])

    succeeded = [o for o in outcomes if o["ok"]]
    assert len(succeeded) == 1, f"鼓次挂池闸失效，双成：{outcomes}"
    rejected = [o for o in outcomes if not o["ok"]]
    assert len(rejected) == 1
    # 闸拒绝须是权限/占用语义，不是 sqlite 写锁崩溃
    assert rejected[0]["err"] == "PermissionError"

    check = sqlite3.connect(str(db_path))
    rows = check.execute(
        "SELECT batch_code, pool_id, vat_id FROM tan_batches "
        "WHERE batch_code IN ('TAN-F12-竞-甲','TAN-F12-竞-乙')"
    ).fetchall()
    check.close()
    assert len(rows) == 1, "正式区只允许一笔并发开账落库"
    assert rows[0][1] == fixture_drum_hung_on_neighbor_pool()["pool_id"]


def test_争用_闸互斥名单独可验_占中再取须拒():
    """锁争用服务层：鼓次挂池闸被持有时，第二持有人必须拿不到。"""
    conn, _ = fresh_db()
    mutex.acquire(conn, GATE_KIND, 99, "holder-A")
    with pytest.raises(PermissionError):
        mutex.acquire(conn, GATE_KIND, 99, "holder-B")
    mutex.release(conn, GATE_KIND, 99, "holder-A")
    # 释放后同闸可再取
    mutex.acquire(conn, GATE_KIND, 99, "holder-B")
    mutex.release(conn, GATE_KIND, 99, "holder-B")
