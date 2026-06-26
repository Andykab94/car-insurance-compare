"""车险对比核心逻辑."""

import sqlite3
from typing import Any


def run_comparison(
    db: sqlite3.Connection,
    vehicle_type_id: int,
    coverages: list[str],
    car_price: float | None = None,
) -> dict[str, Any]:
    """执行车险对比，返回结构化对比结果。

    Args:
        db: 数据库连接
        vehicle_type_id: 车型ID
        coverages: 需要的险种列表，如 ["三者险", "车损险", "车上人员"]
        car_price: 车辆购买价（计算车损险需要）

    Returns:
        {
            "vehicle": {"category": "...", "seats": "..."},
            "compulsory": {"base_premium": 950.0},
            "commercial": {
                "companies": [
                    {
                        "name": "人保车险",
                        "coverages": [
                            {"type": "三者险", "limit": "100万", "premium": 1600.0},
                        ],
                        "total": 1600.0
                    },
                ]
            }
        }
    """
    db.row_factory = sqlite3.Row

    # 1. 获取车型信息
    vehicle = db.execute(
        "SELECT * FROM vehicle_types WHERE id = ?", (vehicle_type_id,)
    ).fetchone()
    if vehicle is None:
        return {"error": "车辆类型不存在"}

    # 2. 获取交强险基准保费
    compulsory = db.execute(
        "SELECT base_premium FROM compulsory_base_rates WHERE vehicle_type_id = ?",
        (vehicle_type_id,),
    ).fetchone()
    compulsory_premium = compulsory["base_premium"] if compulsory else 0

    # 3. 获取所有公司
    companies = db.execute(
        "SELECT id, name, short_name FROM insurance_companies ORDER BY id"
    ).fetchall()

    # 4. 逐公司获取商业险报价
    commercial_results: list[dict] = []
    for company in companies:
        company_coverages: list[dict] = []
        company_total = 0.0

        for coverage_type in coverages:
            plan = db.execute(
                """SELECT * FROM commercial_plans
                   WHERE company_id = ? AND coverage_type = ?
                   ORDER BY liability_limit DESC LIMIT 1""",
                (company["id"], coverage_type),
            ).fetchone()

            if plan is None:
                continue

            premium = plan["premium_rate"]
            # 车损险按车价比例计算
            if coverage_type == "车损险" and car_price and premium < 1:
                premium = round(car_price * premium, 2)

            company_coverages.append({
                "type": plan["coverage_type"],
                "limit": plan["liability_limit"],
                "premium": premium,
            })
            company_total += premium

        if company_coverages:
            commercial_results.append({
                "name": company["short_name"],
                "coverages": company_coverages,
                "total": round(company_total, 2),
            })

    # 按总价排序（最低在前）
    commercial_results.sort(key=lambda c: c["total"])

    return {
        "vehicle": {
            "category": vehicle["category"],
            "seats": vehicle["seats"],
            "usage_type": vehicle["usage_type"],
        },
        "compulsory": {
            "base_premium": compulsory_premium,
        },
        "commercial": {
            "companies": commercial_results,
        },
    }
