"""智能推荐路由."""

import json
from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse

from app.database import get_db
from app.recommendation.profiles import UserProfile
from app.recommendation.engine import RecommendationEngine
from app.recommendation.budget import BudgetOptimizer
from app.recommendation.scorer import CompanyScorer

router = APIRouter()


@router.get("/recommend", response_class=HTMLResponse)
async def recommend_form(request: Request):
    """智能推荐输入表单."""
    db = get_db()
    cities = db.execute(
        "SELECT name, tier, region FROM city_tiers ORDER BY tier, name"
    ).fetchall()
    db.close()
    return request.app.state.templates.TemplateResponse(
        request,
        "recommend.html",
        {"cities": cities},
    )


@router.get("/recommend/result", response_class=HTMLResponse)
async def recommend_result(
    request: Request,
    car_age: int = Query(..., ge=0, le=30),
    city: str = Query(...),
    annual_mileage: int = Query(..., ge=0, le=200000),
    accident_history: int = Query(0, ge=0, le=20),
    budget: float = Query(..., ge=500),
    car_price: float | None = Query(None, ge=0),
):
    """处理用户输入 → 运行推荐引擎 → 返回结果."""
    db = get_db()

    # 1. 查询城市分级
    city_row = db.execute(
        "SELECT tier, region FROM city_tiers WHERE name = ?", (city,)
    ).fetchone()
    if city_row is None:
        city_tier, region = "tier_3", "other"
    else:
        city_tier, region = city_row["tier"], city_row["region"]

    # 2. 构建用户画像
    profile = UserProfile(
        car_age=car_age,
        city=city,
        annual_mileage=annual_mileage,
        accident_history_3yr=accident_history,
        budget=budget,
        car_price=car_price,
    )
    profile.derive(tier=city_tier, region=region)

    # 3. 运行推荐引擎
    engine = RecommendationEngine()
    result = engine.evaluate(profile)

    # 4. 预算分配
    optimizer = BudgetOptimizer(db)
    allocation = optimizer.allocate(profile, result, vehicle_type_id=1)

    # 5. 公司评分（对预算内的推荐险种）
    selected_types = [c["coverage_type"] for c in allocation.coverages_in_budget]
    scorer = CompanyScorer(db)
    companies = scorer.score_companies(1, selected_types, car_price)

    # 6. 可选险种的保费预估
    for opt in result.optional:
        est = optimizer._estimate_premium(
            opt.coverage_type, opt.liability_limit, car_price
        )
        opt.estimated_premium = est if est else 0

    # 7. 保存推荐历史
    try:
        db.execute(
            "INSERT INTO recommendation_history (profile_json, result_json) VALUES (?, ?)",
            (
                json.dumps({
                    "car_age": car_age, "city": city, "annual_mileage": annual_mileage,
                    "accident_history": accident_history, "budget": budget, "car_price": car_price,
                }, ensure_ascii=False),
                json.dumps({
                    "recommended": [{"type": r.coverage_type, "action": r.action} for r in result.recommendations],
                }, ensure_ascii=False),
            ),
        )
        db.commit()
    except Exception:
        pass

    db.close()

    return request.app.state.templates.TemplateResponse(
        request,
        "recommend_result.html",
        {
            "profile": profile,
            "result": result,
            "allocation": allocation,
            "companies": companies,
            "car_price": car_price,
        },
    )
