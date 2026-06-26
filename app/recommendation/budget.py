"""预算优化器 — 按优先级贪心分配，在预算内最大化保障."""

import sqlite3
from dataclasses import dataclass, field
from app.recommendation.profiles import UserProfile
from app.recommendation.engine import RecommendationResult


@dataclass
class BudgetAllocation:
    coverages_in_budget: list[dict] = field(default_factory=list)
    coverages_excluded: list[str] = field(default_factory=list)
    total_estimated: float = 0.0
    remaining_budget: float = 0.0
    warning: str = ""


class BudgetOptimizer:
    """贪心分配器：按优先级从高到低，在预算内逐项添加险种."""

    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def _estimate_premium(
        self,
        coverage_type: str,
        liability_limit: str,
        car_price: float | None,
    ) -> float | None:
        """从数据库获取各公司该险种的最低报价作为预估值。"""
        db = self.db
        db.row_factory = sqlite3.Row

        if coverage_type == "交强险":
            return None  # 交强险单独处理

        if coverage_type == "车损险" and car_price:
            # 车损险按费率 * 车价估算，取各公司最低费率
            row = db.execute(
                """SELECT MIN(premium_rate) as rate FROM commercial_plans
                   WHERE coverage_type = '车损险'""",
            ).fetchone()
            if row and row["rate"] and row["rate"] < 1:
                return round(car_price * row["rate"], 2)
            return None

        if coverage_type == "三者险":
            # 根据保额匹配
            row = db.execute(
                """SELECT MIN(premium_rate) as premium FROM commercial_plans
                   WHERE coverage_type = '三者险' AND liability_limit = ?""",
                (liability_limit,),
            ).fetchone()
            return row["premium"] if row and row["premium"] else None

        # 其他险种：取最低保费
        row = db.execute(
            """SELECT MIN(premium_rate) as premium FROM commercial_plans
               WHERE coverage_type = ?""",
            (coverage_type,),
        ).fetchone()
        return row["premium"] if row and row["premium"] else None

    def allocate(
        self,
        profile: UserProfile,
        result: RecommendationResult,
        vehicle_type_id: int,
    ) -> BudgetAllocation:
        """按优先级排序 recommended 项，贪心分配预算。"""
        # 获取交强险保费（不在商业险预算内，但需告知用户）
        compulsory_row = self.db.execute(
            "SELECT base_premium FROM compulsory_base_rates WHERE vehicle_type_id = ?",
            (vehicle_type_id,),
        ).fetchone()
        compulsory = compulsory_row["base_premium"] if compulsory_row else 950.0

        # 只处理 recommended 且不是交强险的项
        items = [r for r in result.recommended if r.coverage_type != "交强险" and r.priority < 99]
        items.sort(key=lambda r: r.priority)

        remaining = profile.budget - compulsory  # 扣除交强险后的商业险预算

        included = []
        excluded = []

        for item in items:
            if remaining <= 0:
                excluded.append(item.coverage_type)
                continue

            estimated = self._estimate_premium(
                item.coverage_type, item.liability_limit, profile.car_price
            )
            if estimated is None:
                estimated = 0

            if estimated <= remaining:
                included.append({
                    "coverage_type": item.coverage_type,
                    "liability_limit": item.liability_limit,
                    "estimated_premium": estimated,
                    "reason": item.reason,
                    "priority": item.priority,
                })
                remaining -= estimated
            else:
                excluded.append(item.coverage_type)

        total = sum(c["estimated_premium"] for c in included) + compulsory
        remaining_after = profile.budget - total

        warning = ""
        if excluded:
            warning = f"受预算限制，以下推荐险种暂未纳入：{'、'.join(excluded)}。建议提高预算至¥{profile.budget + sum(self._estimate_premium(e, '', profile.car_price) or 0 for e in excluded):.0f}以获得完整保障。"

        return BudgetAllocation(
            coverages_in_budget=included,
            coverages_excluded=excluded,
            total_estimated=round(total, 2),
            remaining_budget=round(remaining_after, 2),
            warning=warning,
        )
