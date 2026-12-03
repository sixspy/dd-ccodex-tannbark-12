"""外置 pH 计空桩：接口保留，暂无设备驱动。"""
from __future__ import annotations

from typing import Any


STUB_STATUS = "未对接"


def meta() -> dict[str, Any]:
    return {
        "name": "外置浸酸 pH 计",
        "status": STUB_STATUS,
        "capabilities": [],
        "note": "题面预留空桩，生产环境需对接探头串口或总线",
    }


def probe_live() -> dict[str, Any]:
    return {
        "ok": False,
        "error": "外置 pH 计空桩，无法读取实时测值",
        "stub": True,
    }


def calibrate(_: dict | None = None) -> dict[str, Any]:
    return {
        "ok": False,
        "error": "空桩不支持现场标定",
        "stub": True,
    }