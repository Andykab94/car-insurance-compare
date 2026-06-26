"""预算推荐器 — 根据车价和用车画像自动建议合理预算范围."""


def suggest_budget_range(
    car_price: float,
    city_tier: str,
    car_age: int,
) -> dict:
    """根据车价 + 城市 + 车龄返回建议预算范围。

    Returns:
        {"low": int, "high": int, "mid": int, "reasons": [str, ...]}
    """
    # 基础范围：按车价
    if car_price < 80000:
        low, high = 1500, 2500
        reasons = [f"车价{car_price/10000:.0f}万以下，基础保障方案即可"]
    elif car_price < 150000:
        low, high = 2500, 4000
        reasons = [f"车价{car_price/10000:.0f}万，建议中等保障方案"]
    elif car_price < 300000:
        low, high = 4000, 6000
        reasons = [f"车价{car_price/10000:.0f}万，建议中高保障方案"]
    else:
        low, high = 6000, 10000
        reasons = [f"车价{car_price/10000:.0f}万以上，建议全面保障方案"]

    # 叠加调整
    adjustments = 0
    if city_tier == "tier_1":
        low += 500
        high += 500
        adjustments += 1
        reasons.append("一线城市豪车多、人伤赔偿标准高，建议提高预算")

    if car_age >= 8:
        low += 500
        high += 500
        adjustments += 1
        reasons.append("老车维修风险增高，建议预留更多保障")

    if car_age <= 1:
        low += 300
        high += 300
        adjustments += 1
        reasons.append("新车价值高，建议适度增加保障预算")

    mid = (low + high) // 2
    return {"low": low, "high": high, "mid": mid, "reasons": reasons}


def format_suggestion(s: dict) -> str:
    """格式化建议范围为可读字符串."""
    return f"{s['low']:,} - {s['high']:,} 元/年"
