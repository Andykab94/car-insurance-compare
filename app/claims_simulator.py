"""理赔模拟器 — 输入事故场景，计算各方案的保险理赔和自付金额."""

from dataclasses import dataclass, field
from enum import Enum


class AccidentType(str, Enum):
    REAR_END = "rear_end"           # 追尾他人车辆
    HIT_PEDESTRIAN = "hit_pedestrian"  # 撞伤行人
    SELF_IGNITION = "self_ignition"     # 车辆自燃
    FLOOD = "flood"                     # 暴雨淹车
    PARKING_SCRATCH = "parking_scratch" # 停车被刮


ACCIDENT_LABELS = {
    "rear_end": "追尾他人车辆",
    "hit_pedestrian": "撞伤行人",
    "self_ignition": "车辆自燃",
    "flood": "暴雨淹车",
    "parking_scratch": "停车被刮",
}


# 交强险赔付上限
COMPULSORY_LIMITS = {
    "property": 2000,       # 财产损失
    "medical": 18000,       # 医疗费用
    "death": 110000,        # 死亡伤残
}


@dataclass
class CoveragePayout:
    coverage_name: str
    pays: float
    note: str


@dataclass
class PlanSimulation:
    """一个保险方案在某个事故下的理赔模拟结果."""
    plan_label: str                         # "方案: 交强险 + 三者险150万 + 不计免赔"
    has_coverage_types: list[str] = field(default_factory=list)
    has_deductible_waiver: bool = False     # 是否有不计免赔
    liability_limit: str = "100万"          # 三者险保额
    payouts: list[CoveragePayout] = field(default_factory=list)
    total_insured_pays: float = 0.0
    out_of_pocket: float = 0.0
    is_best: bool = False


# ═══════════════════════════════════════════
# 交强险理赔
# ═══════════════════════════════════════════

def calc_compulsory(accident_type: str, total_loss: float) -> CoveragePayout:
    """计算交强险赔付."""
    if accident_type == "rear_end":
        pays = min(total_loss, COMPULSORY_LIMITS["property"])
        return CoveragePayout("交强险", pays,
            f"财产损失赔付上限 {COMPULSORY_LIMITS['property']:,} 元")
    elif accident_type == "hit_pedestrian":
        medical_part = min(total_loss, COMPULSORY_LIMITS["medical"])
        pays = medical_part
        note = f"医疗费用赔付上限 {COMPULSORY_LIMITS['medical']:,} 元"
        if total_loss > COMPULSORY_LIMITS["medical"]:
            note += f"（超出部分需三者险承担）"
        return CoveragePayout("交强险", pays, note)
    else:
        return CoveragePayout("交强险", 0, "此类事故不在交强险赔付范围内")


# ═══════════════════════════════════════════
# 三者险理赔
# ═══════════════════════════════════════════

def parse_liability_limit(limit_str: str) -> float:
    """解析三者险保额，如 '100万' → 1000000."""
    try:
        return float(limit_str.replace("万", "")) * 10000
    except (ValueError, AttributeError):
        return 1000000.0  # default


def calc_third_party(
    accident_type: str,
    total_loss: float,
    compulsory_paid: float,
    liability_limit_str: str,
    has_deductible_waiver: bool,
) -> CoveragePayout:
    """计算三者险赔付."""
    if accident_type not in ("rear_end", "hit_pedestrian"):
        return CoveragePayout("三者险", 0, "此类事故三者险不适用")

    remaining = total_loss - compulsory_paid
    if remaining <= 0:
        return CoveragePayout("三者险", 0, "交强险已全额覆盖")

    limit = parse_liability_limit(liability_limit_str)
    effective = min(remaining, limit)

    if has_deductible_waiver:
        note = f"有不计免赔，保险公司全额赔付"
        return CoveragePayout("三者险", effective, note)
    else:
        insurer_pays = round(effective * 0.80, 2)
        self_pay = round(effective * 0.20, 2)
        return CoveragePayout("三者险", insurer_pays,
            f"无不计免赔，保险公司赔付80%（{insurer_pays:,.0f}），自付20%（{self_pay:,.0f}）")


# ═══════════════════════════════════════════
# 车损险理赔
# ═══════════════════════════════════════════

def calc_vehicle_damage(
    accident_type: str,
    total_loss: float,
    car_price: float | None,
    has_vehicle_damage: bool,
    has_deductible_waiver: bool,
) -> CoveragePayout:
    """计算车损险赔付（己方车辆损失）."""
    if not has_vehicle_damage:
        return CoveragePayout("车损险", 0, "未投保车损险")

    # 自燃：车损险不赔自燃
    if accident_type == "self_ignition":
        return CoveragePayout("车损险", 0, "车损险不覆盖自燃损失（需单独购买自燃险）")

    if accident_type not in ("flood", "parking_scratch"):
        return CoveragePayout("车损险", 0, "此类事故不涉及己方车辆损失")

    if car_price is None:
        car_price = total_loss

    capped = min(total_loss, car_price or total_loss)

    if accident_type == "flood":
        # 涉水：车损险只赔非发动机部分
        engine_portion = capped * 0.60  # 发动机约占60%
        non_engine = capped - engine_portion
        if has_deductible_waiver:
            return CoveragePayout("车损险", non_engine,
                "赔付非发动机部分（约40%），发动机需涉水险覆盖")
        else:
            pays = round(non_engine * 0.80, 2)
            return CoveragePayout("车损险", pays,
                f"赔付非发动机部分80%（无不计免赔），发动机需涉水险覆盖")

    if accident_type == "parking_scratch":
        if has_deductible_waiver:
            return CoveragePayout("车损险", capped, "有不计免赔，全额赔付")
        else:
            pays = round(capped * 0.80, 2)
            self_pay = round(capped * 0.20, 2)
            return CoveragePayout("车损险", pays,
                f"无不计免赔，赔付80%（自付20%约{self_pay:,.0f}）")

    return CoveragePayout("车损险", 0, "")


# ═══════════════════════════════════════════
# 特殊险种理赔
# ═══════════════════════════════════════════

def calc_special_coverages(
    accident_type: str,
    total_loss: float,
    car_price: float | None,
    plan_coverages: list[str],
) -> list[CoveragePayout]:
    """计算特殊险种赔付（自燃险、涉水险、划痕险、医保外用药）."""
    results = []

    if accident_type == "self_ignition":
        if "自燃险" in plan_coverages:
            cap = car_price or total_loss
            pays = min(total_loss, cap)
            results.append(CoveragePayout("自燃险", pays, f"赔付车辆自燃损失（上限车价）"))
        else:
            results.append(CoveragePayout("自燃险", 0, "未投保自燃险，全部自付"))

    if accident_type == "flood":
        if "涉水险" in plan_coverages:
            engine_portion = total_loss * 0.60
            results.append(CoveragePayout("涉水险", engine_portion,
                "赔付发动机进水损失（约占总损失60%）"))
        else:
            results.append(CoveragePayout("涉水险", 0, "未投保涉水险，发动机损失自付"))

    if accident_type == "parking_scratch":
        if "划痕险" in plan_coverages:
            cap = 5000  # 划痕险通常上限
            pays = min(total_loss, cap)
            results.append(CoveragePayout("划痕险", pays,
                f"赔付划痕修复费用（上限{cap:,}元）"))
        else:
            results.append(CoveragePayout("划痕险", 0, "未投保划痕险"))

    if accident_type == "hit_pedestrian":
        if "医保外用药" in plan_coverages:
            # 医保外用药补充约15%的医疗费用
            medical_extra = round(total_loss * 0.15, 2)
            results.append(CoveragePayout("医保外用药", medical_extra,
                "覆盖医保外药品费用（约占总医疗费15%）"))
        else:
            medical_extra = round(total_loss * 0.15, 2)
            results.append(CoveragePayout("医保外用药", 0,
                f"未投保医保外用药，自费药约{medical_extra:,.0f}元需自付"))

    return results


# ═══════════════════════════════════════════
# 不计免赔计算
# ═══════════════════════════════════════════

def calc_deductible_effect(
    has_deductible: bool,
    payout: CoveragePayout,
) -> CoveragePayout:
    """如果无不计免赔，在已有赔付上标注自付比例影响."""
    if has_deductible:
        return CoveragePayout("不计免赔", 0, "已购买不计免赔，无需自付")
    else:
        return CoveragePayout("不计免赔", 0, "未购买不计免赔，部分险种需自付20%")


# ═══════════════════════════════════════════
# 完整模拟
# ═══════════════════════════════════════════

def simulate_one_plan(
    accident_type: str,
    total_loss: float,
    car_price: float | None,
    plan_coverages: list[str],
    has_deductible_waiver: bool,
    liability_limit: str,
    plan_label: str,
) -> PlanSimulation:
    """对一个保险方案做完整的理赔模拟."""
    payouts = []

    # 1. 交强险
    cp = calc_compulsory(accident_type, total_loss)
    payouts.append(cp)

    # 2. 三者险
    tp = calc_third_party(accident_type, total_loss, cp.pays, liability_limit, has_deductible_waiver)
    payouts.append(tp)

    # 3. 车损险
    has_vd = "车损险" in plan_coverages
    vd = calc_vehicle_damage(accident_type, total_loss, car_price, has_vd, has_deductible_waiver)
    payouts.append(vd)

    # 4. 特殊险种
    specials = calc_special_coverages(accident_type, total_loss, car_price, plan_coverages)
    payouts.extend(specials)

    # 5. 不计免赔说明
    dd = calc_deductible_effect(has_deductible_waiver, tp)
    payouts.append(dd)

    # 计算总赔付和自付
    total_insured = sum(p.pays for p in payouts)
    out_of_pocket = max(0, round(total_loss - total_insured, 2))

    return PlanSimulation(
        plan_label=plan_label,
        has_coverage_types=plan_coverages,
        has_deductible_waiver=has_deductible_waiver,
        liability_limit=liability_limit,
        payouts=payouts,
        total_insured_pays=round(total_insured, 2),
        out_of_pocket=out_of_pocket,
    )


def simulate_scenarios(
    accident_type: str,
    total_loss: float,
    car_price: float | None,
    coverage_types: list[str],
    liability_limit: str,
) -> list[PlanSimulation]:
    """模拟多个方案变体（有/无不计免赔、不同保额）."""
    results = []

    # 方案A: 推荐方案（有不计免赔）
    base = [c for c in coverage_types if c != "不计免赔"]
    results.append(simulate_one_plan(
        accident_type, total_loss, car_price,
        base, True, liability_limit,
        f"方案A: 完整保障（含不计免赔）",
    ))

    # 方案B: 无不计免赔（对比）
    results.append(simulate_one_plan(
        accident_type, total_loss, car_price,
        base, False, liability_limit,
        f"方案B: 基础保障（无不计免赔）",
    ))

    # 方案C: 最低配置（只有交强险+三者险100万，无不计免赔）
    minimal = ["三者险"]
    results.append(simulate_one_plan(
        accident_type, total_loss, car_price,
        minimal, False, "100万",
        f"方案C: 最低配置（交强+三者100万）",
    ))

    # 排序：自付最少在前
    results.sort(key=lambda r: r.out_of_pocket)

    if results:
        results[0].is_best = True

    return results
