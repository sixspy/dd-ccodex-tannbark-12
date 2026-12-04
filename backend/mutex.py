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


def acquire_in_txn(
    conn: sqlite3.Connection, kind: str, ref_id: int, holder: str
) -> None:
    """鼓次挂池闸取闸：靠 UNIQUE(kind, ref_id) 纯 INSERT 互斥。

    与 acquire 的「同名 holder 可重入」语义不同：闸口面对的是两笔独立
    请求（即便登录人同名也是两个临界区），因此只要 (kind, ref_id) 已占，
    无论 holder 是否同名都必须 IntegrityError → PermissionError 拒绝。
    独立提交，使并发连接立即可见；写锁冲突由 busy_timeout 串行化后，
    第二个请求读到已存在的闸即被拒。
    """
    kind = kind.strip()
    try:
        conn.execute(
            """
            INSERT INTO mutex_locks (kind, ref_id, holder, acquired_at)
            VALUES (?, ?, ?, ?)
            """,
            (kind, ref_id, holder, _now()),
        )
    except sqlite3.IntegrityError as exc:
        row = conn.execute(
            "SELECT holder FROM mutex_locks WHERE kind=? AND ref_id=?",
            (kind, ref_id),
        ).fetchone()
        who = row["holder"] if row else "其他请求"
        raise PermissionError(f"鼓次挂池闸被 {who} 占用") from exc
    conn.commit()


def release_in_txn(
    conn: sqlite3.Connection, kind: str, ref_id: int, holder: str
) -> None:
    """临界区结束清闸（独立提交），供开账成功后调用。"""
    conn.execute(
        "DELETE FROM mutex_locks WHERE kind=? AND ref_id=? AND holder=?",
        (kind, ref_id, holder),
    )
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