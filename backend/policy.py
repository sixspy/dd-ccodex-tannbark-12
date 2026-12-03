"""业务不变量与校验。"""
from __future__ import annotations


class RuleError(Exception):
    """可预期业务拒绝。"""


class PermError(PermissionError):
  pass


def require_text(value: str, label: str, min_len: int = 1, max_len: int = 120) -> str:
    v = (value or "").strip()
    if len(v) < min_len:
        raise RuleError(f"{label}不能为空")
    if len(v) > max_len:
        raise RuleError(f"{label}过长")
    return v


def require_positive(n: float, label: str) -> float:
    try:
        x = float(n)
    except (TypeError, ValueError) as exc:
        raise RuleError(f"{label}须为数字") from exc
    if x <= 0:
        raise RuleError(f"{label}须大于零")
    return x


def require_non_negative(n: float, label: str) -> float:
    try:
        x = float(n)
    except (TypeError, ValueError) as exc:
        raise RuleError(f"{label}须为数字") from exc
    if x < 0:
        raise RuleError(f"{label}不能为负")
    return x


# 浸酸 pH 合理区间（演示口径）
PICKLE_PH_MIN = 1.8
PICKLE_PH_MAX = 3.2

# 厚度检选合格带（毫米）
GAUGE_THICK_MIN = 0.9
GAUGE_THICK_MAX = 1.6

# 未封存鞣液禁止正式结批
LIQUOR_MUST_SEAL_FOR_FORMAL = True

# 厚度不合格禁止裁样发运扣面积
GAUGE_MUST_PASS_FOR_CUT = True