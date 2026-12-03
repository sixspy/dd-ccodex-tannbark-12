"""登录与会话令牌。"""
from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.policy import PermError


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def verify_password(stored: str, offered: str) -> bool:
    return stored == offered


def login(conn: sqlite3.Connection, username: str, password: str) -> dict[str, Any]:
    row = conn.execute(
        "SELECT id, username, password, display_name, role FROM users WHERE username=?",
        (username.strip(),),
    ).fetchone()
    if not row or not verify_password(row["password"], password):
        raise PermError("账号或密码错误")
    token = secrets.token_urlsafe(24)
    conn.execute(
        "INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
        (token, row["id"], _now()),
    )
    conn.commit()
    return {
        "token": token,
        "user": {
            "id": row["id"],
            "username": row["username"],
            "display_name": row["display_name"],
            "role": row["role"],
        },
    }


def logout(conn: sqlite3.Connection, token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token=?", (token,))
    conn.commit()


def require(conn: sqlite3.Connection, token: str | None, write: bool = False) -> dict[str, Any]:
    if not token:
        raise PermError("未登录")
    row = conn.execute(
        """
        SELECT u.id, u.username, u.display_name, u.role
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token=?
        """,
        (token,),
    ).fetchone()
    if not row:
        raise PermError("会话无效")
    user = dict(row)
    if write and user["role"] == "只读":
        raise PermError("只读账号无写权限")
    return user


def audit(conn: sqlite3.Connection, user: str, action: str, detail: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_log (actor, action, detail, logged_at) VALUES (?, ?, ?, ?)",
        (user, action, detail[:500], _now()),
    )
    conn.commit()