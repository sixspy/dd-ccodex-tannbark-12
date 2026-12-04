#!/usr/bin/env python3
"""并发双请求脚本 · race_tb_f12_pool（交接第二联·争用侧）。

事故：丑班鼓次挂到邻池致错浴开账（tannbark-12）。
互斥名「鼓次挂池闸」。两笔开账请求对同一入池单并发提交：
  - 正确行为：一成一拒（PermissionError），正式区 tan_batches 只落一行；
  - 事故行为：双成，两行错/重账。

用法：
  python race_tb_f12_pool.py            # 独立临时库，跑完即弃
  TANNBARK_DB=data/tannbark.db python race_tb_f12_pool.py  # 指定库
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend import store, tan_batch_flow  # noqa: E402

POOL_ID = 2          # POOL-241102，本池鞣槽 V-西-04
HOME_VAT = 4         # 本池主键
RECIPE_ID = 1        # 已封存配方
USER = {"username": "tanner", "display_name": "鞣制工"}


def _open(db_path: Path, code: str, outcomes: list[dict], lock: threading.Lock) -> None:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 8000")
    try:
        row = tan_batch_flow.open_batch(
            conn,
            USER,
            batch_code=code,
            vat_id=HOME_VAT,
            recipe_id=RECIPE_ID,
            pool_id=POOL_ID,
            head_in=10,
        )
        with lock:
            outcomes.append({"code": code, "verdict": "成", "id": row["id"]})
    except Exception as exc:  # noqa: BLE001
        with lock:
            outcomes.append({"code": code, "verdict": "拒", "err": f"{type(exc).__name__}: {exc}"})
    finally:
        conn.close()


def main() -> int:
    db_path = Path(os.environ["TANNBARK_DB"]) if os.environ.get("TANNBARK_DB") \
        else Path(tempfile.mkdtemp(prefix="race-tb12-")) / "race.db"
    seed = store.connect(db_path)
    store.bootstrap(seed)
    before = seed.execute("SELECT COUNT(*) FROM tan_batches").fetchone()[0]
    seed.close()

    # 注入持锁窗口，保证两笔请求在鼓次挂池闸上确定性相撞
    tan_batch_flow._gate_hold_hook = lambda: time.sleep(0.3)

    outcomes: list[dict] = []
    lock = threading.Lock()
    codes = ["RACE-TB12-甲", "RACE-TB12-乙"]
    threads = [threading.Thread(target=_open, args=(db_path, c, outcomes, lock)) for c in codes]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    tan_batch_flow._gate_hold_hook = None

    check = sqlite3.connect(str(db_path))
    after = check.execute("SELECT COUNT(*) FROM tan_batches").fetchone()[0]
    rows = check.execute(
        "SELECT batch_code, pool_id, vat_id FROM tan_batches "
        "WHERE batch_code IN ('RACE-TB12-甲','RACE-TB12-乙')"
    ).fetchall()
    locks_left = check.execute("SELECT COUNT(*) FROM mutex_locks").fetchone()[0]
    check.close()

    print("== 并发双请求 race_tb_f12_pool · 鼓次挂池闸 ==")
    for o in sorted(outcomes, key=lambda x: x["code"]):
        print(f"  {o['code']}: {o['verdict']} {o.get('err', '')}")
    print(f"正式区开账行：{before} -> {after}（净增 {after - before}）")
    print(f"本次落库：{[tuple(r) for r in rows]}")
    print(f"闸残留：{locks_left}（应为 0）")

    ok = (
        len([o for o in outcomes if o["verdict"] == "成"]) == 1
        and len([o for o in outcomes if o["verdict"] == "拒"]) == 1
        and after - before == 1
        and locks_left == 0
    )
    print("结果：", "鼓次挂池闸生效，一成一拒 ✅" if ok else "鼓次挂池闸失效，双成 ❌")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
