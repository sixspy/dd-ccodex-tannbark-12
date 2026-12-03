"""裁样发运与皮面积扣减。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend import gauge_flow, identity, policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def list_orders(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        """
        SELECT o.*, b.bin_code, g.session_code, g.pass_flag
        FROM cut_ship_orders o
        JOIN leather_bins b ON b.id = o.bin_id
        LEFT JOIN gauge_sessions g ON g.id = o.gauge_id
        ORDER BY o.id DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def _lot_for_bin(conn: sqlite3.Connection, bin_id: int) -> int | None:
    row = conn.execute(
        """
        SELECT l.id AS lot_id
        FROM leather_bins bin
        JOIN tan_batches tb ON tb.id = bin.batch_id
        JOIN pool_entries p ON p.id = tb.pool_id
        JOIN hide_lots l ON l.id = p.lot_id
        WHERE bin.id=?
        """,
        (bin_id,),
    ).fetchone()
    return int(row["lot_id"]) if row else None


def _append_ledger(
    conn: sqlite3.Connection,
    lot_id: int,
    ref_kind: str,
    ref_id: int,
    delta: float,
    memo: str,
) -> None:
    lot = conn.execute("SELECT remain_area_m2 FROM hide_lots WHERE id=?", (lot_id,)).fetchone()
    if not lot:
        return
    bal = float(lot["remain_area_m2"]) + delta
    if bal < -0.0001:
        raise policy.RuleError("皮面积余额不足")
    conn.execute(
        "UPDATE hide_lots SET remain_area_m2=? WHERE id=?",
        (round(bal, 4), lot_id),
    )
    conn.execute(
        """
        INSERT INTO hide_area_ledger
        (lot_id, ref_kind, ref_id, delta_m2, balance_m2, logged_at, memo)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (lot_id, ref_kind, ref_id, delta, round(bal, 4), _now(), memo[:200]),
    )


def create_order(
    conn: sqlite3.Connection,
    user: dict,
    *,
    order_code: str,
    bin_id: int,
    gauge_id: int,
    sample_m2: float,
    ship_to: str = "",
) -> dict:
    order_code = policy.require_text(order_code, "发运单号")
    sample_m2 = policy.require_positive(sample_m2, "裁样面积")
    if conn.execute(
        "SELECT id FROM cut_ship_orders WHERE order_code=?", (order_code,)
    ).fetchone():
        raise policy.RuleError("发运单号重复")
    bin_row = conn.execute("SELECT * FROM leather_bins WHERE id=?", (bin_id,)).fetchone()
    if not bin_row:
        raise policy.RuleError("库位不存在")
    if float(bin_row["used_m2"]) < sample_m2 - 0.0001:
        raise policy.RuleError("库位在库面积不足裁样")
    gauge_flow.require_pass_gauge(conn, gauge_id)
    gauge = conn.execute("SELECT batch_id FROM gauge_sessions WHERE id=?", (gauge_id,)).fetchone()
    if bin_row["batch_id"] and gauge and int(gauge["batch_id"]) != int(bin_row["batch_id"]):
        raise policy.RuleError("厚度检选与库位批次不一致")
    conn.execute(
        """
        INSERT INTO cut_ship_orders
        (order_code, bin_id, gauge_id, sample_m2, ship_to, status, created_at)
        VALUES (?, ?, ?, ?, ?, '草稿', ?)
        """,
        (order_code, bin_id, gauge_id, sample_m2, ship_to or "", _now()),
    )
    conn.commit()
    identity.audit(conn, user["username"], "建裁样发运单", order_code)
    oid = conn.execute(
        "SELECT id FROM cut_ship_orders WHERE order_code=?", (order_code,)
    ).fetchone()["id"]
    return dict(conn.execute("SELECT * FROM cut_ship_orders WHERE id=?", (oid,)).fetchone())


def ship_order(conn: sqlite3.Connection, user: dict, order_id: int) -> dict:
    order = conn.execute("SELECT * FROM cut_ship_orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        raise policy.RuleError("发运单不存在")
    if order["status"] == "已发运":
        return dict(order)
    if order["gauge_id"]:
        gauge_flow.require_pass_gauge(conn, int(order["gauge_id"]))
    bin_row = conn.execute("SELECT * FROM leather_bins WHERE id=?", (order["bin_id"],)).fetchone()
    new_used = float(bin_row["used_m2"]) - float(order["sample_m2"])
    if new_used < -0.0001:
        raise policy.RuleError("库位面积不足以发运")
    conn.execute(
        "UPDATE leather_bins SET used_m2=?, updated_at=? WHERE id=?",
        (max(0.0, new_used), _now(), order["bin_id"]),
    )
    if int(order["deduct_area"]) == 1:
        lot_id = _lot_for_bin(conn, int(order["bin_id"]))
        if lot_id:
            _append_ledger(
                conn,
                lot_id,
                "cut_ship",
                order_id,
                -float(order["sample_m2"]),
                f"发运扣减 {order['order_code']}",
            )
    conn.execute(
        "UPDATE cut_ship_orders SET status='已发运', shipped_at=? WHERE id=?",
        (_now(), order_id),
    )
    conn.commit()
    identity.audit(conn, user["username"], "裁样发运", order["order_code"])
    return dict(conn.execute("SELECT * FROM cut_ship_orders WHERE id=?", (order_id,)).fetchone())


def ledger_for_lot(conn: sqlite3.Connection, lot_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM hide_area_ledger WHERE lot_id=? ORDER BY id",
        (lot_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def order_detail(conn: sqlite3.Connection, order_id: int) -> dict[str, Any]:
    order = conn.execute("SELECT * FROM cut_ship_orders WHERE id=?", (order_id,)).fetchone()
    if not order:
        raise policy.RuleError("发运单不存在")
    gauge = None
    if order["gauge_id"]:
        gauge = gauge_flow.session_detail(conn, int(order["gauge_id"]))
    return {"order": dict(order), "gauge": gauge}