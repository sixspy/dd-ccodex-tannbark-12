"""鞣液配方与封存。"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend import identity, policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _checksum(recipe: sqlite3.Row) -> str:
    blob = "|".join(
        [
            str(recipe["recipe_code"]),
            str(recipe["tannin_pct"]),
            str(recipe["salt_pct"]),
            str(recipe["fatliquor_pct"]),
            str(recipe["target_ph"]),
            str(recipe["version"]),
        ]
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def list_recipes(conn: sqlite3.Connection, sealed_only: bool | None = None) -> list[dict]:
    if sealed_only is True:
        rows = conn.execute(
            "SELECT * FROM liquor_recipes WHERE sealed=1 ORDER BY id DESC"
        ).fetchall()
    elif sealed_only is False:
        rows = conn.execute(
            "SELECT * FROM liquor_recipes WHERE sealed=0 ORDER BY id DESC"
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM liquor_recipes ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def create_recipe(
    conn: sqlite3.Connection,
    user: dict,
    *,
    recipe_code: str,
    tannin_pct: float,
    salt_pct: float,
    fatliquor_pct: float,
    target_ph: float,
    note: str = "",
) -> dict:
    recipe_code = policy.require_text(recipe_code, "配方编号")
    for label, val in (
        ("鞣剂比例", tannin_pct),
        ("盐比例", salt_pct),
        ("加脂比例", fatliquor_pct),
    ):
        policy.require_non_negative(val, label)
    target_ph = policy.require_positive(target_ph, "目标 pH")
    total = float(tannin_pct) + float(salt_pct) + float(fatliquor_pct)
    if total > 100.0:
        raise policy.RuleError("各组分比例之和不能超过 100")
    if conn.execute(
        "SELECT id FROM liquor_recipes WHERE recipe_code=?", (recipe_code,)
    ).fetchone():
        raise policy.RuleError("配方编号已存在")
    conn.execute(
        """
        INSERT INTO liquor_recipes
        (recipe_code, tannin_pct, salt_pct, fatliquor_pct, target_ph,
         author, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            recipe_code,
            tannin_pct,
            salt_pct,
            fatliquor_pct,
            target_ph,
            user["display_name"],
            note or "",
            _now(),
        ),
    )
    conn.commit()
    identity.audit(conn, user["username"], "新建鞣液配方", recipe_code)
    rid = conn.execute(
        "SELECT id FROM liquor_recipes WHERE recipe_code=?", (recipe_code,)
    ).fetchone()["id"]
    return dict(conn.execute("SELECT * FROM liquor_recipes WHERE id=?", (rid,)).fetchone())


def bump_version(conn: sqlite3.Connection, user: dict, recipe_id: int) -> dict:
    row = conn.execute("SELECT * FROM liquor_recipes WHERE id=?", (recipe_id,)).fetchone()
    if not row:
        raise policy.RuleError("配方不存在")
    if row["sealed"]:
        raise policy.RuleError("已封存配方禁止改版本")
    new_ver = int(row["version"]) + 1
    conn.execute(
        "UPDATE liquor_recipes SET version=? WHERE id=?",
        (new_ver, recipe_id),
    )
    conn.commit()
    identity.audit(conn, user["username"], "配方升版", str(recipe_id))
    return dict(conn.execute("SELECT * FROM liquor_recipes WHERE id=?", (recipe_id,)).fetchone())


def seal_recipe(
    conn: sqlite3.Connection,
    user: dict,
    *,
    recipe_id: int,
    event_code: str,
    memo: str = "",
) -> dict[str, Any]:
    event_code = policy.require_text(event_code, "封存单号")
    row = conn.execute("SELECT * FROM liquor_recipes WHERE id=?", (recipe_id,)).fetchone()
    if not row:
        raise policy.RuleError("配方不存在")
    if row["sealed"]:
        raise policy.RuleError("配方已封存")
    if conn.execute(
        "SELECT id FROM liquor_seal_events WHERE event_code=?", (event_code,)
    ).fetchone():
        raise policy.RuleError("封存单号重复")
    chk = _checksum(row)
    conn.execute(
        """
        INSERT INTO liquor_seal_events (recipe_id, event_code, checksum, sealed_by, sealed_at, memo)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (recipe_id, event_code, chk, user["display_name"], _now(), memo or ""),
    )
    conn.execute(
        """
        UPDATE liquor_recipes SET sealed=1, seal_ref=?, sealed_at=?, sealed_by=?
        WHERE id=?
        """,
        (event_code, _now(), user["display_name"], recipe_id),
    )
    conn.commit()
    identity.audit(conn, user["username"], "封存鞣液配方", event_code)
    return {
        "recipe": dict(conn.execute("SELECT * FROM liquor_recipes WHERE id=?", (recipe_id,)).fetchone()),
        "checksum": chk,
    }


def list_seal_events(conn: sqlite3.Connection, recipe_id: int | None = None) -> list[dict]:
    if recipe_id:
        rows = conn.execute(
            """
            SELECT e.*, r.recipe_code
            FROM liquor_seal_events e
            JOIN liquor_recipes r ON r.id = e.recipe_id
            WHERE e.recipe_id=?
            ORDER BY e.id DESC
            """,
            (recipe_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT e.*, r.recipe_code
            FROM liquor_seal_events e
            JOIN liquor_recipes r ON r.id = e.recipe_id
            ORDER BY e.id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def require_sealed(conn: sqlite3.Connection, recipe_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM liquor_recipes WHERE id=?", (recipe_id,)).fetchone()
    if not row:
        raise policy.RuleError("配方不存在")
    if not row["sealed"]:
        raise policy.RuleError("未封存鞣液配方禁止开正式鞣制结批")
    return row