"""失败测甲（写路径）：夹具「鼓次挂错邻池」复现——错挂仍增正式开账。

主链路：鼓次号挂错池号致错浴开账。
甲路径口径（取舍写死，禁止两路并用）：鼓次池号校验与正式开账写入放进
同一数据库事务；未齐套则事务失败，正式区 tan_batches 不增行。
本事故只认夹具「鼓次挂错邻池」，不借邻题口径。
"""
from __future__ import annotations

import sqlite3

import pytest

from backend import policy, tan_batch_flow
from tests.tb_f12_support import (
    NEIGHBOR_VAT_ID,
    fixture_drum_hung_on_neighbor_pool,
    fresh_db,
    count_formal_open_rows,
)


def test_甲_错挂邻池_写口必须拒写且正式区零增行():
    """见红点：现状写口放行错挂，tan_batches 凭空多一行正式开账。"""
    conn, _ = fresh_db()
    fx = fixture_drum_hung_on_neighbor_pool()
    before = count_formal_open_rows(conn)

    with pytest.raises(policy.RuleError) as exc:
        tan_batch_flow.open_batch(
            conn,
            fx["user"],
            batch_code="TAN-F12-甲-001",
            vat_id=fx["neighbor_vat_id"],   # 声明挂邻池鞣槽 3
            recipe_id=fx["recipe_id"],
            pool_id=fx["pool_id"],          # 入池单本属鞣槽 4
            head_in=fx["head_in"],
        )

    # 失败信息须点明鼓次外键必须等于本池主键
    assert "池" in str(exc.value)
    after = count_formal_open_rows(conn)
    assert after == before, "事务失败时正式区不得增行（落库边界）"

    # 邻池鞣槽状态不得被错账推动
    vat = conn.execute("SELECT status FROM tann_vats WHERE id=?", (NEIGHBOR_VAT_ID,)).fetchone()
    assert dict(vat)["status"] == "待检"


def test_甲_错挂拒绝后_同库连接仍可按本池正常开账():
    """事务回滚不得污染连接；按本池主键开账应成功，仅此一行落库。"""
    conn, _ = fresh_db()
    fx = fixture_drum_hung_on_neighbor_pool()
    before = count_formal_open_rows(conn)

    with pytest.raises(policy.RuleError):
        tan_batch_flow.open_batch(
            conn,
            fx["user"],
            batch_code="TAN-F12-甲-拒",
            vat_id=fx["neighbor_vat_id"],
            recipe_id=fx["recipe_id"],
            pool_id=fx["pool_id"],
            head_in=fx["head_in"],
        )

    ok = tan_batch_flow.open_batch(
        conn,
        fx["user"],
        batch_code="TAN-F12-甲-正",
        vat_id=fx["home_vat_id"],
        recipe_id=fx["recipe_id"],
        pool_id=fx["pool_id"],
        head_in=fx["head_in"],
    )
    assert ok["vat_id"] == fx["home_vat_id"]
    assert ok["pool_id"] == fx["pool_id"]
    assert count_formal_open_rows(conn) == before + 1


def test_甲_事务原子性_校验失败不留半截写痕():
    """未齐套整笔拒写：无开账行、无鞣槽状态翻转、无锁残留。"""
    conn, _ = fresh_db()
    fx = fixture_drum_hung_on_neighbor_pool()

    with pytest.raises(policy.RuleError):
        tan_batch_flow.open_batch(
            conn,
            fx["user"],
            batch_code="TAN-F12-甲-痕",
            vat_id=fx["neighbor_vat_id"],
            recipe_id=fx["recipe_id"],
            pool_id=fx["pool_id"],
            head_in=fx["head_in"],
        )

    assert conn.execute(
        "SELECT COUNT(*) FROM tan_batches WHERE batch_code='TAN-F12-甲-痕'"
    ).fetchone()[0] == 0
    assert conn.execute(
        "SELECT COUNT(*) FROM mutex_locks"
    ).fetchone()[0] == 0
    assert conn.execute(
        "SELECT COUNT(*) FROM audit_log WHERE detail='TAN-F12-甲-痕'"
    ).fetchone()[0] == 0
