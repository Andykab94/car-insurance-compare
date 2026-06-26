"""公司评分器 — 多因子综合排名，不只看价格."""

import sqlite3
from dataclasses import dataclass, field
from app.recommendation.profiles import UserProfile


# 各公司理赔服务口碑分（0-10，基于行业认知估算，后续爬取真实评价迭代）
COMPANY_REPUTATION: dict[str, float] = {
    "人保车险": 9.0,
    "平安车险": 8.5,
    "太保车险": 8.0,
    "国寿财险": 7.5,
    "中华保险": 7.0,
    "大地保险": 7.5,
}

# 评分权重
WEIGHT_PRICE = 0.50       # 价格竞争力
WEIGHT_COVERAGE = 0.25    # 险种覆盖完整度
WEIGHT_LIMIT = 0.15       # 高保额可选性
WEIGHT_REPUTATION = 0.10  # 理赔服务口碑


@dataclass
class ScoredCompany:
    name: str
    total_premium: float
    coverage_count: int
    has_high_coverage: bool
    reputation: float
    score: float
    coverages: list[dict] = field(default_factory=list)


class CompanyScorer:
    """多因子公司评分。"""

    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def score_companies(
        self,
        vehicle_type_id: int,
        selected_coverages: list[str],
        car_price: float | None,
    ) -> list[ScoredCompany]:
        """对所有公司按综合评分排序。"""
        db = self.db
        db.row_factory = sqlite3.Row

        companies = db.execute(
            "SELECT id, name, short_name FROM insurance_companies"
        ).fetchall()

        # 收集各公司评分数据
        scored = []
        max_total = 0.0
        for company in companies:
            company_total = 0.0
            company_coverages = []

            for coverage_type in selected_coverages:
                row = db.execute(
                    """SELECT * FROM commercial_plans
                       WHERE company_id = ? AND coverage_type = ?
                       ORDER BY liability_limit DESC LIMIT 1""",
                    (company["id"], coverage_type),
                ).fetchone()
                if row is None:
                    continue
                premium = row["premium_rate"]
                if coverage_type == "车损险" and car_price and premium < 1:
                    premium = round(car_price * premium, 2)
                company_coverages.append({
                    "type": row["coverage_type"],
                    "limit": row["liability_limit"],
                    "premium": premium,
                })
                company_total += premium

            if company_total > max_total:
                max_total = company_total

            reputation = COMPANY_REPUTATION.get(company["short_name"], 7.0)
            scored.append(ScoredCompany(
                name=company["short_name"],
                total_premium=round(company_total, 2),
                coverage_count=len(company_coverages),
                has_high_coverage=any(
                    "150万" in c["limit"] or "200万" in c["limit"]
                    for c in company_coverages
                ),
                reputation=reputation,
                score=0.0,  # computed below
                coverages=company_coverages,
            ))

        # 归一化并计算综合评分
        for s in scored:
            price_score = 10 * (1 - s.total_premium / max_total) if max_total > 0 else 10
            coverage_score = 10 * (s.coverage_count / len(selected_coverages)) if selected_coverages else 10
            limit_score = 10 if s.has_high_coverage else 5
            reputation_score = s.reputation

            s.score = round(
                WEIGHT_PRICE * price_score
                + WEIGHT_COVERAGE * coverage_score
                + WEIGHT_LIMIT * limit_score
                + WEIGHT_REPUTATION * reputation_score,
                1,
            )

        scored.sort(key=lambda s: s.score, reverse=True)
        return scored
