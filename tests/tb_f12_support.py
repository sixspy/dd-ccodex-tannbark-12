"""tannbark-12 事故测试共享辅助：独立临时库 + 夹具「鼓次挂错邻池」。

事故指纹（丑班鼓次挂到邻池致错浴开账）与夹具「鼓次挂错邻池」同窗对读：
夹具只描述本事故——鼓次开账时把入池单挂到了邻池（鼓次 vat_id 与池账
pool_entries.vat_id 不一致），不得借任何邻题口径。
"""
from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

from backend import store

# 鼓次挂池闸（争用段互斥名，写在策略口径里，测试与源码共用）
GATE_KIND = "drum_pool_gate"

# 种子里的可用锚点（见 fixtures/seed.json）
SEALED_RECIPE_ID = 1          # LIQ-QT-12，已封存，可走正式开账
POOL_NEIGHBOR_ID = 2          # POOL-241102：本池鞣槽 V-西-04（vat_id=4），浸酸已结
HOME_VAT_ID = 4               # 池 2 的本池主键
NEIGHBOR_VAT_ID = 3           # 邻池 V-西-03，丑班误挂目标
HEAD_IN = 10


def fresh_db() -> tuple[sqlite3.Connection, Path]:
    """每个用例一座独立临时库，登录栈与数据文件保持原部署（SQLite + seed）。"""
    tmp = Path(tempfile.mkdtemp(prefix="tb12-")) / "case.db"
    conn = store.connect(tmp)
    conn.execute("PRAGMA busy_timeout = 5000")
    store.bootstrap(conn)
    return conn, tmp


def fixture_drum_hung_on_neighbor_pool() -> dict:
    """夹具「鼓次挂错邻池」：返回事故复现所需的错挂参数包。

    本池=鞣槽 4（pool_entries.id=2 的 vat_id），邻池=鞣槽 3。
    开账请求若带 pool_id=2 却声明 vat_id=3，即为「鼓次号挂错池号」。
    """
    return {
        "name": "鼓次挂错邻池",
        "fingerprint": "丑班鼓次挂到邻池致错浴开账",
        "pool_id": POOL_NEIGHBOR_ID,
        "home_vat_id": HOME_VAT_ID,
        "neighbor_vat_id": NEIGHBOR_VAT_ID,
        "recipe_id": SEALED_RECIPE_ID,
        "head_in": HEAD_IN,
        "user": {"username": "tanner", "display_name": "鞣制工"},
    }


def count_formal_open_rows(conn: sqlite3.Connection) -> int:
    """正式区（tan_batches）开账行数——落库边界断言口径。"""
    return int(conn.execute("SELECT COUNT(*) FROM tan_batches").fetchone()[0])


def inject_hung_row(conn: sqlite3.Connection, *, batch_code: str) -> None:
    """故障注入：绕过写口，直接落一条「挂到邻池」的错账。

    仅用于池账页对账测试，模拟旧写口曾放行的错挂行；新写口本身必须拒收。
    """
    fx = fixture_drum_hung_on_neighbor_pool()
    conn.execute(
        """
        INSERT INTO tan_batches
        (batch_code, vat_id, recipe_id, pool_id, head_in, status,
         formal_close, close_mode, operator, started_at, closed_at, note)
        VALUES (?, ?, ?, ?, ?, '鞣制中', 0, '', '鞣制工',
                '2026-12-04T00:00:00+00:00', '', '故障注入:鼓次挂错邻池')
        """,
        (
            batch_code,
            fx["neighbor_vat_id"],
            fx["recipe_id"],
            fx["pool_id"],
            fx["head_in"],
        ),
    )
    conn.commit()
