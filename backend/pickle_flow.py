"""浸酸测值场次。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend import identity, policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def list_runs(conn: sqlite3.Connection, pool_id: int | None = None) -> list[dict]:
    if pool_id:
        rows = conn.execute(
            """
            SELECT r.*, p.entry_code
            FROM pickle_runs r
            JOIN pool_entries p ON p.id = r.pool_id
            WHERE r.pool_id=?
            ORDER BY r.id DESC
            """,
            (pool_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT r.*, p.entry_code
            FROM pickle_runs r
            JOIN pool_entries p ON p.id = r.pool_id
            ORDER BY r.id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def open_run(
    conn: sqlite3.Connection,
    user: dict,
    *,
    run_code: str,
    pool_id: int,
    target_ph: float,
) -> dict:
    run_code = policy.require_text(run_code, "浸酸场次号")
    target_ph = policy.require_positive(target_ph, "目标 pH")
    pool = conn.execute("SELECT * FROM pool_entries WHERE id=?", (pool_id,)).fetchone()
    if not pool:
        raise policy.RuleError("入池记录不存在")
    if pool["status"] != "浸泡中":
        raise policy.RuleError("入池已结束，禁止开浸酸")
    if conn.execute("SELECT id FROM pickle_runs WHERE run_code=?", (run_code,)).fetchone():
        raise policy.RuleError("浸酸场次号重复")
    open_other = conn.execute(
        "SELECT id FROM pickle_runs WHERE pool_id=? AND closed=0",
        (pool_id,),
    ).fetchone()
    if open_other:
        raise policy.RuleError("该池已有未结浸酸场次")
    conn.execute(
        """
        INSERT INTO pickle_runs (run_code, pool_id, target_ph, operator, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (run_code, pool_id, target_ph, user["display_name"], _now()),
    )
    conn.commit()
    identity.audit(conn, user["username"], "开浸酸场次", run_code)
    rid = conn.execute("SELECT id FROM pickle_runs WHERE run_code=?", (run_code,)).fetchone()["id"]
    return dict(conn.execute("SELECT * FROM pickle_runs WHERE id=?", (rid,)).fetchone())


def add_reading(
    conn: sqlite3.Connection,
    user: dict,
    *,
    run_id: int,
    ph_value: float,
    acid_pct: float = 0.0,
    source: str = "人工",
) -> dict:
    run = conn.execute("SELECT * FROM pickle_runs WHERE id=?", (run_id,)).fetchone()
    if not run:
        raise policy.RuleError("浸酸场次不存在")
    if run["closed"]:
        raise policy.RuleError("浸酸场次已结")
    ph_value = float(ph_value)
    if ph_value < policy.PICKLE_PH_MIN or ph_value > policy.PICKLE_PH_MAX:
        raise policy.RuleError(
            f"pH 须在 {policy.PICKLE_PH_MIN}～{policy.PICKLE_PH_MAX} 之间"
        )
    seq_row = conn.execute(
        "SELECT COALESCE(MAX(seq),0) AS m FROM pickle_readings WHERE run_id=?",
        (run_id,),
    ).fetchone()
    seq = int(seq_row["m"]) + 1
    conn.execute(
        """
        INSERT INTO pickle_readings (run_id, seq, ph_value, acid_pct, sampled_at, source)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (run_id, seq, ph_value, float(acid_pct), _now(), source[:20]),
    )
    conn.commit()
    identity.audit(conn, user["username"], "浸酸测值", f"run={run_id} seq={seq}")
    return dict(
        conn.execute(
            "SELECT * FROM pickle_readings WHERE run_id=? AND seq=?",
            (run_id, seq),
        ).fetchone()
    )


def list_readings(conn: sqlite3.Connection, run_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM pickle_readings WHERE run_id=? ORDER BY seq",
        (run_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def close_run(conn: sqlite3.Connection, user: dict, run_id: int) -> dict:
    run = conn.execute("SELECT * FROM pickle_runs WHERE id=?", (run_id,)).fetchone()
    if not run:
        raise policy.RuleError("浸酸场次不存在")
    if run["closed"]:
        return dict(run)
    readings = list_readings(conn, run_id)
    if len(readings) < 2:
        raise policy.RuleError("须至少两条浸酸测值才能结场")
    avg_ph = sum(r["ph_value"] for r in readings) / len(readings)
    gap = abs(avg_ph - float(run["target_ph"]))
    if gap > 0.25:
        raise policy.RuleError("平均 pH 偏离目标过多，不能结场")
    conn.execute(
        """
        UPDATE pickle_runs SET closed=1, status='已结', closed_at=?
        WHERE id=?
        """,
        (_now(), run_id),
    )
    conn.commit()
    identity.audit(conn, user["username"], "浸酸结场", run["run_code"])
    return dict(conn.execute("SELECT * FROM pickle_runs WHERE id=?", (run_id,)).fetchone())


def run_summary(conn: sqlite3.Connection, run_id: int) -> dict[str, Any]:
    run = conn.execute("SELECT * FROM pickle_runs WHERE id=?", (run_id,)).fetchone()
    if not run:
        raise policy.RuleError("浸酸场次不存在")
    readings = list_readings(conn, run_id)
    avg = None
    if readings:
        avg = round(sum(r["ph_value"] for r in readings) / len(readings), 3)
    return {"run": dict(run), "readings": readings, "avg_ph": avg}