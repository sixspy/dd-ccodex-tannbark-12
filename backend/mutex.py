"""实体级互斥，防止并发结批与重复扣面积。"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def acquire(conn: sqlite3.Connection, kind: str, ref_id: int, holder: str, ttl_sec: int = 900) -> None:
    kind = kind.strip()
    conn.execute(
        """
        INSERT INTO mutex_locks (kind, ref_id, holder, acquired_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(kind, ref_id) DO UPDATE SET
          holder=excluded.holder,
          acquired_at=excluded.acquired_at
        WHERE mutex_locks.holder = excluded.holder
        """,
        (kind, ref_id, holder, _now()),
    )
    row = conn.execute(
        "SELECT holder FROM mutex_locks WHERE kind=? AND ref_id=?",
        (kind, ref_id),
    ).fetchone()
    if row and row["holder"] != holder:
        raise PermissionError(f"资源被 {row['holder']} 占用")
    conn.commit()


def release(conn: sqlite3.Connection, kind: str, ref_id: int, holder: str) -> None:
    conn.execute(
        "DELETE FROM mutex_locks WHERE kind=? AND ref_id=? AND holder=?",
        (kind, ref_id, holder),
    )
    conn.commit()


def list_locks(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT id, kind, ref_id, holder, acquired_at FROM mutex_locks ORDER BY acquired_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]