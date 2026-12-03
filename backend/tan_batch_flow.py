"""鞣制场次与结批。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend import identity, liquor_seal_flow, mutex, policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def list_batches(conn: sqlite3.Connection, vat_id: int | None = None) -> list[dict]:
    if vat_id:
        rows = conn.execute(
            """
            SELECT b.*, v.vat_code, r.recipe_code, r.sealed
            FROM tan_batches b
            JOIN tann_vats v ON v.id = b.vat_id
            JOIN liquor_recipes r ON r.id = b.recipe_id
            WHERE b.vat_id=?
            ORDER BY b.id DESC
            """,
            (vat_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT b.*, v.vat_code, r.recipe_code, r.sealed
            FROM tan_batches b
            JOIN tann_vats v ON v.id = b.vat_id
            JOIN liquor_recipes r ON r.id = b.recipe_id
            ORDER BY b.id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def open_batch(
    conn: sqlite3.Connection,
    user: dict,
    *,
    batch_code: str,
    vat_id: int,
    recipe_id: int,
    pool_id: int | None,
    head_in: int,
    note: str = "",
) -> dict:
    batch_code = policy.require_text(batch_code, "鞣制场次号")
    head_in = int(policy.require_positive(head_in, "进场头数"))
    vat = conn.execute("SELECT * FROM tann_vats WHERE id=?", (vat_id,)).fetchone()
    if not vat:
        raise policy.RuleError("鞣槽不存在")
    recipe = conn.execute("SELECT * FROM liquor_recipes WHERE id=?", (recipe_id,)).fetchone()
    if not recipe:
        raise policy.RuleError("鞣液配方不存在")
    if head_in > int(vat["capacity_heads"]):
        raise policy.RuleError("进场头数超过鞣槽容量")
    if pool_id:
        pool = conn.execute("SELECT * FROM pool_entries WHERE id=?", (pool_id,)).fetchone()
        if not pool:
            raise policy.RuleError("入池记录不存在")
        closed_pick = conn.execute(
            """
            SELECT id FROM pickle_runs WHERE pool_id=? AND closed=1
            ORDER BY id DESC LIMIT 1
            """,
            (pool_id,),
        ).fetchone()
        if not closed_pick:
            raise policy.RuleError("须先完成浸酸测值结场才能开鞣")
    if conn.execute(
        "SELECT id FROM tan_batches WHERE batch_code=?", (batch_code,)
    ).fetchone():
        raise policy.RuleError("鞣制场次号重复")
    active = conn.execute(
        "SELECT id FROM tan_batches WHERE vat_id=? AND status='鞣制中'",
        (vat_id,),
    ).fetchone()
    if active:
        raise policy.RuleError("该鞣槽已有在制场次")
    conn.execute(
        """
        INSERT INTO tan_batches
        (batch_code, vat_id, recipe_id, pool_id, head_in, operator, started_at, note)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            batch_code,
            vat_id,
            recipe_id,
            pool_id,
            head_in,
            user["display_name"],
            _now(),
            note or "",
        ),
    )
    conn.execute("UPDATE tann_vats SET status='鞣制中' WHERE id=?", (vat_id,))
    conn.commit()
    identity.audit(conn, user["username"], "开鞣制场次", batch_code)
    bid = conn.execute(
        "SELECT id FROM tan_batches WHERE batch_code=?", (batch_code,)
    ).fetchone()["id"]
    return dict(conn.execute("SELECT * FROM tan_batches WHERE id=?", (bid,)).fetchone())


def close_batch(
    conn: sqlite3.Connection,
    user: dict,
    *,
    batch_id: int,
    mode: str,
) -> dict:
    mode = (mode or "").strip()
    if mode not in ("informal", "formal"):
        raise policy.RuleError("结批模式须为 informal 或 formal")
    row = conn.execute("SELECT * FROM tan_batches WHERE id=?", (batch_id,)).fetchone()
    if not row:
        raise policy.RuleError("鞣制场次不存在")
    if row["status"] != "鞣制中":
        raise policy.RuleError("场次不在鞣制中")
    mutex.acquire(conn, "tan_batch", batch_id, user["username"])
    try:
        if mode == "formal":
            if policy.LIQUOR_MUST_SEAL_FOR_FORMAL:
                liquor_seal_flow.require_sealed(conn, int(row["recipe_id"]))
        else:
            recipe = conn.execute(
                "SELECT sealed FROM liquor_recipes WHERE id=?",
                (row["recipe_id"],),
            ).fetchone()
            if recipe and recipe["sealed"]:
                raise policy.RuleError("已封存配方场次不允许非正式结批")
        formal = 1 if mode == "formal" else 0
        status = "正式结批" if formal else "临时结批"
        conn.execute(
            """
            UPDATE tan_batches
            SET status=?, formal_close=?, close_mode=?, closed_at=?
            WHERE id=?
            """,
            (status, formal, mode, _now(), batch_id),
        )
        conn.execute(
            "UPDATE tann_vats SET status='待检' WHERE id=?",
            (row["vat_id"],),
        )
        conn.commit()
        identity.audit(conn, user["username"], status, row["batch_code"])
    finally:
        mutex.release(conn, "tan_batch", batch_id, user["username"])
    return dict(conn.execute("SELECT * FROM tan_batches WHERE id=?", (batch_id,)).fetchone())


def batch_detail(conn: sqlite3.Connection, batch_id: int) -> dict[str, Any]:
    batch = conn.execute(
        """
        SELECT b.*, v.vat_code, r.recipe_code, r.sealed AS recipe_sealed
        FROM tan_batches b
        JOIN tann_vats v ON v.id = b.vat_id
        JOIN liquor_recipes r ON r.id = b.recipe_id
        WHERE b.id=?
        """,
        (batch_id,),
    ).fetchone()
    if not batch:
        raise policy.RuleError("鞣制场次不存在")
    gauges = conn.execute(
        "SELECT * FROM gauge_sessions WHERE batch_id=? ORDER BY id",
        (batch_id,),
    ).fetchall()
    return {"batch": dict(batch), "gauges": [dict(g) for g in gauges]}