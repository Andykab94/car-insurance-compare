"""车险推荐规则 — 每条规则是纯函数，返回 Recommendation 或 None."""

from dataclasses import dataclass, field
from app.recommendation.profiles import UserProfile


@dataclass
class Recommendation:
    coverage_type: str      # "三者险"
    liability_limit: str    # "150万" / "1万/座"
    action: str             # "recommended" | "skip" | "optional"
    priority: int           # 1 (必须) ~ 4 (锦上添花)
    reason: str             # 中文解释


# ═══════════════════════════════════════════
# 规则定义
# ═══════════════════════════════════════════

def rule_compulsory(p: UserProfile) -> Recommendation | None:
    return Recommendation(
        coverage_type="交强险",
        liability_limit="法定",
        action="recommended",
        priority=1,
        reason="交强险是国家法定强制险种，不买不能上路，必须投保。",
    )


def rule_third_party_base(p: UserProfile) -> Recommendation | None:
    return Recommendation(
        coverage_type="三者险",
        liability_limit="100万",
        action="recommended",
        priority=1,
        reason="三者险是上路基本保障，赔偿对方人伤和财产损失。100万是当前城市路况的最低推荐保额。",
    )


def rule_third_party_high(p: UserProfile) -> Recommendation | None:
    """一线城市或高里程或有出险记录 → 建议升级到150万."""
    if p.is_tier1_city or p.is_high_mileage or p.has_accident_history:
        reasons = []
        if p.is_tier1_city:
            reasons.append("一线城市豪车多、人伤赔偿标准高")
        if p.is_high_mileage:
            reasons.append("年行驶里程较高，事故概率相对增加")
        if p.has_accident_history:
            reasons.append("有出险记录，建议提高保额以应对潜在风险")
        return Recommendation(
            coverage_type="三者险",
            liability_limit="150万",
            action="recommended",
            priority=1,
            reason="；".join(reasons) + "，建议投保150万以获更充分保障。",
        )
    return None


def rule_damage_old_car(p: UserProfile) -> Recommendation | None:
    if p.car_age >= 5:
        return Recommendation(
            coverage_type="车损险",
            liability_limit="按车价",
            action="recommended",
            priority=2,
            reason=f"车龄{p.car_age}年，零部件老化、维修成本上升，建议购买车损险保障车辆本身。",
        )
    return None


def rule_damage_new_car(p: UserProfile) -> Recommendation | None:
    if p.car_age <= 2 and p.budget > 5000:
        return Recommendation(
            coverage_type="车损险",
            liability_limit="按车价",
            action="recommended",
            priority=2,
            reason=f"新车价值较高（仅{p.car_age}年），建议购买车损险降低意外维修损失。",
        )
    return None


def rule_damage_optional(p: UserProfile) -> Recommendation | None:
    if 3 <= p.car_age <= 4 and p.budget < 4000:
        return Recommendation(
            coverage_type="车损险",
            liability_limit="按车价",
            action="optional",
            priority=3,
            reason="车龄适中且预算有限，车损险可酌情考虑。若车辆价值较高仍建议投保，价值较低的代步车可省略。",
        )
    return None


def rule_occupant(p: UserProfile) -> Recommendation | None:
    if p.is_high_mileage:
        return Recommendation(
            coverage_type="车上人员",
            liability_limit="1万/座",
            action="recommended",
            priority=2,
            reason=f"年行驶里程{p.annual_mileage}公里，驾乘时间较长，建议为车上人员添加责任保障。",
        )
    return None


def rule_deductible(p: UserProfile) -> Recommendation | None:
    if p.has_accident_history or p.car_age < 3:
        reasons = []
        if p.has_accident_history:
            reasons.append("有出险记录")
        if p.car_age < 3:
            reasons.append("新车")
        return Recommendation(
            coverage_type="不计免赔",
            liability_limit="—",
            action="recommended",
            priority=2,
            reason="、".join(reasons) + "，购买不计免赔可大幅降低事故自付比例，避免理赔时自掏腰包。",
        )
    return None


def rule_spontaneous(p: UserProfile) -> Recommendation | None:
    if p.car_age >= 8:
        return Recommendation(
            coverage_type="自燃险",
            liability_limit="按车价",
            action="recommended",
            priority=3,
            reason=f"车龄{p.car_age}年，线路老化风险显著增加，建议投保自燃险以防意外自燃损失。",
        )
    return None


def rule_flood(p: UserProfile) -> Recommendation | None:
    if p.is_southern:
        return Recommendation(
            coverage_type="涉水险",
            liability_limit="—",
            action="optional",
            priority=3,
            reason="所在地区夏季多暴雨/台风，涉水险可保障发动机进水造成的损失。若停车位地势较高或极少雨天出行，可省略。",
        )
    return None


def rule_scratch(p: UserProfile) -> Recommendation | None:
    if p.car_age <= 2:
        return Recommendation(
            coverage_type="划痕险",
            liability_limit="—",
            action="optional",
            priority=4,
            reason="新车外观保护，轻微划痕可理赔修复。车龄超过2-3年后划痕险性价比下降，届时可不续保。",
        )
    return None


def rule_medical_extra(p: UserProfile) -> Recommendation | None:
    return Recommendation(
        coverage_type="医保外用药",
        liability_limit="—",
        action="recommended",
        priority=2,
        reason="三者险仅赔付医保目录内用药，遇到对方使用进口药/自费药时需自掏腰包。医保外用药责任险（约50-100元/年）即可填补这一缺口。",
    )


def rule_old_car_skip_damage(p: UserProfile) -> Recommendation | None:
    """旧车残值低 → 建议跳过车损险."""
    if p.car_age > 10 and p.car_price and p.car_price < 50000:
        return Recommendation(
            coverage_type="车损险",
            liability_limit="按车价",
            action="skip",
            priority=99,
            reason=f"车龄{p.car_age}年且车辆残值较低（约{p.car_price}元），车损险保费相对车价而言性价比不高。建议将省下的预算加保三者险，保障更实用。",
        )
    return None


def rule_low_budget_warning(p: UserProfile) -> Recommendation | None:
    """预算极低时给出警告."""
    if p.is_low_budget:
        return Recommendation(
            coverage_type="预算提醒",
            liability_limit="—",
            action="recommended",
            priority=0,
            reason=f"您的预算（¥{p.budget:.0f}）低于基础车险方案门槛。交强险+三者险最低约需¥1200。建议将预算提高至¥2000以上以获得基本保障。",
        )
    return None


# ═══════════════════════════════════════════
# 规则注册表
# ═══════════════════════════════════════════

ALL_RULES = [
    rule_compulsory,
    rule_third_party_base,
    rule_third_party_high,
    rule_damage_old_car,
    rule_damage_new_car,
    rule_damage_optional,
    rule_occupant,
    rule_deductible,
    rule_spontaneous,
    rule_flood,
    rule_scratch,
    rule_medical_extra,
    rule_old_car_skip_damage,
    rule_low_budget_warning,
]
