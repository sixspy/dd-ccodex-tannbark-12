"""成革库位与入库。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend import identity, policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def list_bins(conn: sqlite3.Connection, status: str | None = None) -> list[dict]:
    if status:
        rows = conn.execute(
            """
            SELECT b.*, t.batch_code
            FROM leather_bins b
            LEFT JOIN tan_batches t ON t.id = b.batch_id
            WHERE b.status=?
            ORDER BY b.bin_code
            """,
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT b.*, t.batch_code
            FROM leather_bins b
            LEFT JOIN tan_batches t ON t.id = b.batch_id
            ORDER BY b.bin_code
            """
        ).fetchall()
    return [dict(r) for r in rows]


def assign_bin(
    conn: sqlite3.Connection,
    user: dict,
    *,
    bin_id: int,
    batch_id: int,
    area_m2: float,
) -> dict:
    area_m2 = policy.require_positive(area_m2, "入库面积")
    bin_row = conn.execute("SELECT * FROM leather_bins WHERE id=?", (bin_id,)).fetchone()
    if not bin_row:
        raise policy.RuleError("库位不存在")
    batch = conn.execute("SELECT * FROM tan_batches WHERE id=?", (batch_id,)).fetchone()
    if not batch:
        raise policy.RuleError("鞣制场次不存在")
    if batch["formal_close"] != 1:
        raise policy.RuleError("须正式结批后才能入库位")
    free = float(bin_row["capacity_m2"]) - float(bin_row["used_m2"])
    if area_m2 > free + 0.001:
        raise policy.RuleError("库位剩余容量不足")
    new_used = float(bin_row["used_m2"]) + area_m2
    status = "在库" if new_used > 0 else "空置"
    conn.execute(
        """
        UPDATE leather_bins
        SET batch_id=?, used_m2=?, status=?, updated_at=?
        WHERE id=?
        """,
        (batch_id, new_used, status, _now(), bin_id),
    )
    conn.commit()
    identity.audit(conn, user["username"], "成革入库位", f"bin={bin_id}")
    return dict(conn.execute("SELECT * FROM leather_bins WHERE id=?", (bin_id,)).fetchone())


def release_bin(conn: sqlite3.Connection, user: dict, bin_id: int) -> dict:
    row = conn.execute("SELECT * FROM leather_bins WHERE id=?", (bin_id,)).fetchone()
    if not row:
        raise policy.RuleError("库位不存在")
    open_cut = conn.execute(
        "SELECT id FROM cut_ship_orders WHERE bin_id=? AND status != '已发运'",
        (bin_id,),
    ).fetchone()
    if open_cut:
        raise policy.RuleError("库位仍有未完成发运单")
    conn.execute(
        """
        UPDATE leather_bins
        SET batch_id=NULL, used_m2=0, status='空置', updated_at=?
        WHERE id=?
        """,
        (_now(), bin_id),
    )
    conn.commit()
    identity.audit(conn, user["username"], "释放库位", str(bin_id))
    return dict(conn.execute("SELECT * FROM leather_bins WHERE id=?", (bin_id,)).fetchone())


def bin_detail(conn: sqlite3.Connection, bin_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT b.*, t.batch_code, t.formal_close
        FROM leather_bins b
        LEFT JOIN tan_batches t ON t.id = b.batch_id
        WHERE b.id=?
        """,
        (bin_id,),
    ).fetchone()
    if not row:
        raise policy.RuleError("库位不存在")
    orders = conn.execute(
        "SELECT * FROM cut_ship_orders WHERE bin_id=? ORDER BY id DESC",
        (bin_id,),
    ).fetchall()
    return {"bin": dict(row), "orders": [dict(o) for o in orders]}