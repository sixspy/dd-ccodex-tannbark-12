"""厚度检选。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend import identity, policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _verdict(thick_mm: float) -> tuple[int, str]:
    if policy.GAUGE_THICK_MIN <= thick_mm <= policy.GAUGE_THICK_MAX:
        return 1, "合格"
    if thick_mm < policy.GAUGE_THICK_MIN:
        return 0, "偏薄"
    return 0, "偏厚"


def list_sessions(conn: sqlite3.Connection, batch_id: int | None = None) -> list[dict]:
    if batch_id:
        rows = conn.execute(
            """
            SELECT g.*, b.batch_code
            FROM gauge_sessions g
            JOIN tan_batches b ON b.id = g.batch_id
            WHERE g.batch_id=?
            ORDER BY g.id DESC
            """,
            (batch_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT g.*, b.batch_code
            FROM gauge_sessions g
            JOIN tan_batches b ON b.id = g.batch_id
            ORDER BY g.id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def record_gauge(
    conn: sqlite3.Connection,
    user: dict,
    *,
    session_code: str,
    batch_id: int,
    sample_no: str,
    thick_mm: float,
    note: str = "",
) -> dict:
    session_code = policy.require_text(session_code, "检选单号")
    sample_no = policy.require_text(sample_no, "样片号")
    thick_mm = policy.require_positive(thick_mm, "厚度毫米")
    batch = conn.execute("SELECT * FROM tan_batches WHERE id=?", (batch_id,)).fetchone()
    if not batch:
        raise policy.RuleError("鞣制场次不存在")
    if batch["status"] not in ("正式结批", "临时结批"):
        raise policy.RuleError("鞣制场次未结批，不能厚度检")
    if conn.execute(
        "SELECT id FROM gauge_sessions WHERE session_code=?", (session_code,)
    ).fetchone():
        raise policy.RuleError("检选单号重复")
    flag, verdict = _verdict(thick_mm)
    conn.execute(
        """
        INSERT INTO gauge_sessions
        (session_code, batch_id, sample_no, thick_mm, pass_flag, verdict,
         inspector, inspected_at, note)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            session_code,
            batch_id,
            sample_no,
            thick_mm,
            flag,
            verdict,
            user["display_name"],
            _now(),
            note or "",
        ),
    )
    conn.commit()
    identity.audit(conn, user["username"], "厚度检选", f"{session_code} {verdict}")
    gid = conn.execute(
        "SELECT id FROM gauge_sessions WHERE session_code=?", (session_code,)
    ).fetchone()["id"]
    return dict(conn.execute("SELECT * FROM gauge_sessions WHERE id=?", (gid,)).fetchone())


def require_pass_gauge(conn: sqlite3.Connection, gauge_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM gauge_sessions WHERE id=?", (gauge_id,)).fetchone()
    if not row:
        raise policy.RuleError("厚度检选记录不存在")
    if policy.GAUGE_MUST_PASS_FOR_CUT and not row["pass_flag"]:
        raise policy.RuleError("未合格厚度检禁止裁样发运扣面积")
    return row


def session_detail(conn: sqlite3.Connection, session_id: int) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT g.*, b.batch_code, b.formal_close
        FROM gauge_sessions g
        JOIN tan_batches b ON b.id = g.batch_id
        WHERE g.id=?
        """,
        (session_id,),
    ).fetchone()
    if not row:
        raise policy.RuleError("检选记录不存在")
    return dict(row)