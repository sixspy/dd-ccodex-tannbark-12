"""生皮入池与批次台账。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend import identity, policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def list_species(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM hide_species ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def list_vats(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM tann_vats ORDER BY vat_code").fetchall()
    return [dict(r) for r in rows]


def list_lots(conn: sqlite3.Connection, status: str | None = None) -> list[dict]:
    if status:
        rows = conn.execute(
            """
            SELECT h.*, s.name AS species_name
            FROM hide_lots h
            JOIN hide_species s ON s.id = h.species_id
            WHERE h.status=?
            ORDER BY h.id DESC
            """,
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT h.*, s.name AS species_name
            FROM hide_lots h
            JOIN hide_species s ON s.id = h.species_id
            ORDER BY h.id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def lock_lot(conn: sqlite3.Connection, user: dict, lot_id: int) -> dict:
    policy.require_positive(lot_id, "批次")
    row = conn.execute("SELECT * FROM hide_lots WHERE id=?", (lot_id,)).fetchone()
    if not row:
        raise policy.RuleError("生皮批次不存在")
    if row["locked"]:
        return dict(row)
    conn.execute("UPDATE hide_lots SET locked=1 WHERE id=?", (lot_id,))
    conn.commit()
    identity.audit(conn, user["username"], "锁定生皮批次", f"lot={lot_id}")
    return dict(conn.execute("SELECT * FROM hide_lots WHERE id=?", (lot_id,)).fetchone())


def list_pools(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        """
        SELECT p.*, l.lot_code, v.vat_code
        FROM pool_entries p
        JOIN hide_lots l ON l.id = p.lot_id
        JOIN tann_vats v ON v.id = p.vat_id
        ORDER BY p.id DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def open_pool(
    conn: sqlite3.Connection,
    user: dict,
    *,
    entry_code: str,
    lot_id: int,
    vat_id: int,
    soak_hours: float,
    note: str = "",
) -> dict:
    entry_code = policy.require_text(entry_code, "入池单号")
    soak_hours = policy.require_positive(soak_hours, "浸泡时长")
    lot = conn.execute("SELECT * FROM hide_lots WHERE id=?", (lot_id,)).fetchone()
    if not lot:
        raise policy.RuleError("生皮批次不存在")
    if not lot["locked"]:
        raise policy.RuleError("生皮批次未锁定，禁止入池")
    vat = conn.execute("SELECT * FROM tann_vats WHERE id=?", (vat_id,)).fetchone()
    if not vat:
        raise policy.RuleError("鞣槽不存在")
    if vat["status"] != "空闲" and vat["status"] != "浸泡中":
        raise policy.RuleError("鞣槽状态不允许再入池")
    if conn.execute(
        "SELECT id FROM pool_entries WHERE entry_code=?", (entry_code,)
    ).fetchone():
        raise policy.RuleError("入池单号已存在")
    conn.execute(
        """
        INSERT INTO pool_entries
        (entry_code, lot_id, vat_id, soak_hours, operator, status, entered_at, note)
        VALUES (?, ?, ?, ?, ?, '浸泡中', ?, ?)
        """,
        (entry_code, lot_id, vat_id, soak_hours, user["display_name"], _now(), note or ""),
    )
    conn.execute("UPDATE hide_lots SET status='已入池' WHERE id=?", (lot_id,))
    conn.execute("UPDATE tann_vats SET status='浸泡中' WHERE id=?", (vat_id,))
    conn.commit()
    identity.audit(conn, user["username"], "生皮入池", entry_code)
    pid = conn.execute("SELECT id FROM pool_entries WHERE entry_code=?", (entry_code,)).fetchone()["id"]
    return dict(conn.execute("SELECT * FROM pool_entries WHERE id=?", (pid,)).fetchone())


def release_pool(conn: sqlite3.Connection, user: dict, pool_id: int) -> dict:
    row = conn.execute("SELECT * FROM pool_entries WHERE id=?", (pool_id,)).fetchone()
    if not row:
        raise policy.RuleError("入池记录不存在")
    if row["status"] == "已出池":
        return dict(row)
    open_pick = conn.execute(
        "SELECT id FROM pickle_runs WHERE pool_id=? AND closed=0",
        (pool_id,),
    ).fetchone()
    if open_pick:
        raise policy.RuleError("浸酸场次未结，禁止出池")
    conn.execute(
        "UPDATE pool_entries SET status='已出池' WHERE id=?",
        (pool_id,),
    )
    conn.execute(
        "UPDATE tann_vats SET status='空闲' WHERE id=?",
        (row["vat_id"],),
    )
    conn.commit()
    identity.audit(conn, user["username"], "生皮出池", str(pool_id))
    return dict(conn.execute("SELECT * FROM pool_entries WHERE id=?", (pool_id,)).fetchone())


def pool_reconcile(conn: sqlite3.Connection) -> list[dict]:
    """池账页对账：逐池核对挂在该池上的鼓次是否外键=本池主键。

    tannbark-12 事故（丑班鼓次挂到邻池致错浴开账）的对账侧防线：
    写口已整笔拒写邻池串号，但旧账若有错挂行，池账页必须显式标红，
    不得刷成合法假绿。返回结构供鼓次页/池账页同窗对读。
    """
    pools = conn.execute(
        """
        SELECT p.id AS pool_id, p.entry_code, p.vat_id AS home_vat_id,
               v.vat_code AS home_vat_code
        FROM pool_entries p
        JOIN tann_vats v ON v.id = p.vat_id
        ORDER BY p.id
        """
    ).fetchall()
    ledger: list[dict] = []
    for p in pools:
        batches = conn.execute(
            """
            SELECT b.id AS batch_id, b.batch_code, b.vat_id AS batch_vat_id,
                   bv.vat_code AS batch_vat_code, b.status, b.formal_close
            FROM tan_batches b
            JOIN tann_vats bv ON bv.id = b.vat_id
            WHERE b.pool_id=?
            ORDER BY b.id
            """,
            (p["pool_id"],),
        ).fetchall()
        rows: list[dict] = []
        mismatch = 0
        for b in batches:
            consistent = int(b["batch_vat_id"]) == int(p["home_vat_id"])
            if not consistent:
                mismatch += 1
            rows.append(
                {
                    "batch_id": b["batch_id"],
                    "batch_code": b["batch_code"],
                    "batch_vat_id": b["batch_vat_id"],
                    "batch_vat_code": b["batch_vat_code"],
                    "consistent": consistent,
                    "issue": (
                        ""
                        if consistent
                        else "鼓次外键≠本池主键：鼓次挂错邻池，错浴开账"
                    ),
                    "status": b["status"],
                    "formal_close": b["formal_close"],
                }
            )
        ledger.append(
            {
                "pool_id": p["pool_id"],
                "entry_code": p["entry_code"],
                "vat_id": p["home_vat_id"],
                "vat_code": p["home_vat_code"],
                "mismatch_count": mismatch,
                "batches": rows,
            }
        )
    return ledger


def pool_detail(conn: sqlite3.Connection, pool_id: int) -> dict[str, Any]:
    pool = conn.execute(
        """
        SELECT p.*, l.lot_code, l.gross_area_m2, v.vat_code
        FROM pool_entries p
        JOIN hide_lots l ON l.id = p.lot_id
        JOIN tann_vats v ON v.id = p.vat_id
        WHERE p.id=?
        """,
        (pool_id,),
    ).fetchone()
    if not pool:
        raise policy.RuleError("入池记录不存在")
    pickles = conn.execute(
        "SELECT * FROM pickle_runs WHERE pool_id=? ORDER BY id",
        (pool_id,),
    ).fetchall()
    reconcile = next(
        (item for item in pool_reconcile(conn) if item["pool_id"] == pool_id),
        None,
    )
    return {
        "pool": dict(pool),
        "pickle_runs": [dict(r) for r in pickles],
        "reconcile": reconcile,
    }