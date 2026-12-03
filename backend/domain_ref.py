"""制革工艺参考表与换算（手册页调用）。"""
from __future__ import annotations

from typing import Any

TAN_PROCESS_STEPS = [
    {"step": 1, "name": "生皮分选", "desc": "按原皮瑕疵与规格分档，登记头数与毛面积。"},
    {"step": 2, "name": "清水浸水", "desc": "控制水温与时间，使原皮充分回水。"},
    {"step": 3, "name": "浸灰脱毛", "desc": "碱性工序，除去毛发，须控制膨胀度。"},
    {"step": 4, "name": "浸酸", "desc": "降低 pH，为鞣剂渗透创造条件，须连续测值。"},
    {"step": 5, "name": "鞣液配制", "desc": "按配方称量鞣剂、盐、加脂剂，双人复核。"},
    {"step": 6, "name": "配方封存", "desc": "封存后生成校验摘要，正式批次仅引用已封存配方。"},
    {"step": 7, "name": "鞣制循环", "desc": "控制浴比、温度与翻动，记录进出场次。"},
    {"step": 8, "name": "厚度检选", "desc": "按样片测厚，不合格不得进入裁样发运扣面积。"},
    {"step": 9, "name": "成革入库", "desc": "按库位容量平方米计量上架。"},
    {"step": 10, "name": "裁样发运", "desc": "裁切样片发运，同步扣减原皮面积台账。"},
]

SPECIES_GRADE_TABLE: list[dict[str, Any]] = [
    {"species": "黄牛皮", "grade": "A", "min_area_m2": 4.2, "defect_max": 2},
    {"species": "黄牛皮", "grade": "B", "min_area_m2": 3.6, "defect_max": 5},
    {"species": "黄牛皮", "grade": "C", "min_area_m2": 3.0, "defect_max": 8},
    {"species": "绵羊皮", "grade": "A", "min_area_m2": 0.9, "defect_max": 3},
    {"species": "绵羊皮", "grade": "B", "min_area_m2": 0.75, "defect_max": 6},
    {"species": "山羊皮", "grade": "A", "min_area_m2": 0.65, "defect_max": 3},
    {"species": "猪皮", "grade": "A", "min_area_m2": 1.1, "defect_max": 4},
    {"species": "猪皮", "grade": "B", "min_area_m2": 0.9, "defect_max": 7},
]

TANNIN_TYPES = [
    {"code": "QT", "name": "栲胶", "ph_range": "3.8-4.5", "note": "植物鞣，收缩少"},
    {"code": "WT", "name": "白鞣", "ph_range": "3.2-4.0", "note": "浅色胚革"},
    {"code": "CH", "name": "铬鞣", "ph_range": "3.5-4.2", "note": "湿蓝，渗透快"},
    {"code": "AL", "name": "铝鞣", "ph_range": "3.0-3.8", "note": "航空航天软革"},
    {"code": "SY", "name": "合成鞣", "ph_range": "3.3-4.3", "note": "匀染助渗"},
]

DEFECT_CODES = [
    {"code": "L01", "name": "刀伤", "action": "降级或转工业革"},
    {"code": "L02", "name": "虫斑", "action": "分拣另处"},
    {"code": "L03", "name": "厚度不匀", "action": "返揉或挑厚检"},
    {"code": "L04", "name": "颜色发花", "action": "禁止高档发运"},
    {"code": "L05", "name": "松面", "action": "加脂返工"},
    {"code": "L06", "name": "粒纹损伤", "action": "降级"},
    {"code": "L07", "name": "含油过高", "action": "脱脂再鞣"},
    {"code": "L08", "name": "面积虚高", "action": "复核皮面积台账"},
]

VAT_TEMP_PROFILE = [
    {"phase": "浸水", "temp_c": 18, "tolerance": 2},
    {"phase": "浸酸", "temp_c": 20, "tolerance": 1},
    {"phase": "初鞣", "temp_c": 28, "tolerance": 2},
    {"phase": "复鞣", "temp_c": 35, "tolerance": 2},
    {"phase": "中和", "temp_c": 32, "tolerance": 2},
    {"phase": "加脂", "temp_c": 38, "tolerance": 3},
]

THICKNESS_BY_USE = [
    {"use": "鞋面革", "mm_min": 1.0, "mm_max": 1.4},
    {"use": "皮带革", "mm_min": 3.0, "mm_max": 3.8},
    {"use": "沙发革", "mm_min": 1.1, "mm_max": 1.6},
    {"use": "手套革", "mm_min": 0.6, "mm_max": 0.9},
    {"use": "汽车座垫", "mm_min": 1.2, "mm_max": 1.5},
]

CUSTOMER_SEGMENTS = [
    {"seg": "高端箱包", "species": ["黄牛皮"], "thick_mm": 1.2, "note": "粒面完整"},
    {"seg": "劳保鞋", "species": ["黄牛皮", "猪皮"], "thick_mm": 1.3, "note": "耐磨"},
    {"seg": "裘皮辅料", "species": ["绵羊皮"], "thick_mm": 0.8, "note": "轻软"},
    {"seg": "工业垫片", "species": ["猪皮", "山羊皮"], "thick_mm": 1.0, "note": "强度优先"},
]


def suggest_pick_ph(species_name: str) -> float:
    key = (species_name or "").strip()
    if "牛" in key:
        return 2.8
    if "羊" in key:
        return 2.6
    if "猪" in key:
        return 2.9
    return 2.7


def area_per_head(species_name: str, grade: str = "B") -> float | None:
    for row in SPECIES_GRADE_TABLE:
        if row["species"] == species_name and row["grade"] == grade:
            return float(row["min_area_m2"])
    return None


def tannin_dose_kg(area_m2: float, tannin_pct: float, bath_ratio: float = 1.2) -> float:
    """按面积与浴比估算鞣剂用量（演示）。"""
    base = max(area_m2, 0.1) * bath_ratio * 12.0
    return round(base * float(tannin_pct) / 100.0, 2)


def shrink_estimate(soak_hours: float, acid_ph: float) -> float:
    """收缩率粗算（演示，非标准）。"""
    h = max(soak_hours, 1.0)
    return round(0.08 + 0.01 * max(0.0, 3.0 - acid_ph) + 0.002 * h, 4)


def handbook() -> dict[str, Any]:
    return {
        "steps": TAN_PROCESS_STEPS,
        "species_grades": SPECIES_GRADE_TABLE,
        "tannins": TANNIN_TYPES,
        "defects": DEFECT_CODES,
        "vat_temps": VAT_TEMP_PROFILE,
        "thickness_uses": THICKNESS_BY_USE,
        "customers": CUSTOMER_SEGMENTS,
    }


LONG_GLOSSARY: list[dict[str, str]] = [
    {"term": "浸酸", "defn": "用酸降低皮坯 pH，打开纤维便于鞣剂结合。"},
    {"term": "鞣液", "defn": "含鞣剂、盐及助剂的浴液，配方须封存后才用于正式结批。"},
    {"term": "结批", "defn": "一场鞣制结束关账；正式结批绑定已封存配方。"},
    {"term": "厚度检", "defn": "对成革样片测厚，判定可否进入裁样发运。"},
    {"term": "库位", "defn": "成革按平方米计量的立体货架单元。"},
    {"term": "扣皮面积", "defn": "裁样发运时从原皮批次剩余面积中扣减。"},
    {"term": "浴比", "defn": "鞣液体积或质量与生皮质量之比。"},
    {"term": "粒面", "defn": "天然表皮纹理层，高档革须保持完整。"},
    {"term": "加脂", "defn": "向皮纤维填充油脂以改善柔软度。"},
    {"term": "空桩", "defn": "预留接口但尚未对接外设驱动的模块。"},
]
for i in range(1, 41):
    LONG_GLOSSARY.append(
        {
            "term": f"工序备忘{i:02d}",
            "defn": f"车间口述规范条目{i:02d}：交接班时核对槽温、pH 与头数，不得以口头变更替代封存配方。",
        }
    )


def glossary() -> list[dict[str, str]]:
    return LONG_GLOSSARY