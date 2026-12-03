"""浴温探头空桩：接口保留，暂无设备驱动。"""
from __future__ import annotations

from typing import Any


STUB_STATUS = "未对接"


def meta() -> dict[str, Any]:
    return {
        "name": "鞣槽浴温探头",
        "status": STUB_STATUS,
        "capabilities": [],
        "note": "题面预留空桩，生产环境需对接温度变送器",
    }


def read_vat_temp(_vat_code: str) -> dict[str, Any]:
    return {
        "ok": False,
        "error": "浴温探头空桩，无法读取实时温度",
        "stub": True,
        "vat_code": _vat_code,
    }


def list_channels() -> list[dict[str, Any]]:
    return []