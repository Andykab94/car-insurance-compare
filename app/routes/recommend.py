"""智能推荐路由."""

import json
import secrets
from datetime import datetime
from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse

from app.database import get_db
from app.recommendation.profiles import UserProfile
from app.recommendation.engine import RecommendationEngine
from app.recommendation.budget import BudgetOptimizer
from app.recommendation.scorer import CompanyScorer
from app.recommendation.budget_suggester import suggest_budget_range
from app.claims_simulator import (
    simulate_scenarios, ACCIDENT_LABELS,
)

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


@router.get("/recommend/suggest-budget", response_class=HTMLResponse)
async def suggest_budget(
    request: Request,
    car_price: float = Query(..., ge=0),
    city: str = Query(...),
    car_age: int = Query(..., ge=0, le=30),
):
    """根据车价+城市+车龄推荐预算范围."""
    db = get_db()
    city_row = db.execute(
        "SELECT tier FROM city_tiers WHERE name = ?", (city,)
    ).fetchone()
    city_tier = city_row["tier"] if city_row else "tier_3"
    db.close()

    suggestion = suggest_budget_range(car_price, city_tier, car_age)
    # Pre-format numbers for template
    suggestion["low_fmt"] = f"{suggestion['low']:,}"
    suggestion["high_fmt"] = f"{suggestion['high']:,}"
    suggestion["mid_fmt"] = f"{suggestion['mid']:,}"

    # Return with HX-Trigger to auto-fill budget input
    response = request.app.state.templates.TemplateResponse(
        request,
        "partials/budget_suggestion.html",
        {"suggestion": suggestion},
    )
    response.headers["HX-Trigger"] = json.dumps(
        {"setBudgetValue": suggestion["mid"]}
    )
    return response


@router.get("/recommend/coverage-comparison", response_class=HTMLResponse)
async def coverage_comparison(
    request: Request,
    coverage: list[str] = Query(...),
    car_price: float | None = Query(None),
):
    """逐险种比价表 — HTMX 懒加载."""
    db = get_db()

    companies = db.execute(
        "SELECT id, short_name FROM insurance_companies ORDER BY id"
    ).fetchall()

    rows = []
    # Track min/max per column
    col_mins: dict[int, float] = {}
    col_maxs: dict[int, float] = {}

    # First pass: collect all premiums
    for company in companies:
        row_cells = []
        row_total = 0.0
        for ci, cov_type in enumerate(coverage):
            plan = db.execute(
                """SELECT * FROM commercial_plans
                   WHERE company_id = ? AND coverage_type = ?
                   ORDER BY liability_limit DESC LIMIT 1""",
                (company["id"], cov_type),
            ).fetchone()
            premium = 0.0
            if plan:
                premium = plan["premium_rate"]
                if cov_type == "车损险" and car_price and premium < 1:
                    premium = round(car_price * premium, 2)
            row_cells.append(premium)
            row_total += premium

            # Update min/max
            if ci not in col_mins or premium < col_mins[ci]:
                col_mins[ci] = premium
            if ci not in col_maxs or premium > col_maxs[ci]:
                col_maxs[ci] = premium

        rows.append({
            "name": company["short_name"],
            "cells_raw": row_cells,
            "total": round(row_total, 2),
        })

    # Second pass: mark cheapest/priciest
    result_rows = []
    for row in rows:
        cells = []
        for ci, premium in enumerate(row["cells_raw"]):
            is_cheapest = premium == col_mins.get(ci) and premium > 0
            is_priciest = premium == col_maxs.get(ci) and premium > 0 and len(coverage) > 1
            cells.append({
                "premium": premium,
                "is_cheapest": is_cheapest,
                "is_priciest": is_priciest,
            })
        result_rows.append({"name": row["name"], "cells": cells, "total": row["total"]})

    db.close()
    return request.app.state.templates.TemplateResponse(
        request,
        "partials/coverage_comparison.html",
        {
            "coverage_names": coverage,
            "rows": result_rows,
        },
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

    # 7. 保存推荐历史 + 生成分享链接
    share_id = None
    try:
        share_id = secrets.token_urlsafe(6)[:8]
        db.execute(
            "INSERT INTO recommendation_history (profile_json, result_json, share_id) VALUES (?, ?, ?)",
            (
                json.dumps({
                    "car_age": car_age, "city": city, "annual_mileage": annual_mileage,
                    "accident_history": accident_history, "budget": budget, "car_price": car_price,
                }, ensure_ascii=False),
                json.dumps({
                    "recommended": [{"type": r.coverage_type, "action": r.action} for r in result.recommendations],
                }, ensure_ascii=False),
                share_id,
            ),
        )
        db.commit()
    except Exception:
        share_id = None

    db.close()

    # 构建逐险种比价的查询参数
    from urllib.parse import urlencode
    coverage_params = []
    for c in selected_types:
        coverage_params.append(("coverage", c))
    coverage_query = urlencode(coverage_params)
    if car_price:
        coverage_query += f"&car_price={car_price}"

    return request.app.state.templates.TemplateResponse(
        request,
        "recommend_result.html",
        {
            "profile": profile,
            "result": result,
            "allocation": allocation,
            "companies": companies,
            "car_price": car_price,
            "selected_types": selected_types,
            "coverage_query": coverage_query,
            "share_id": share_id,
        },
    )


# ═══════════════════════════════════════════
# 理赔模拟器
# ═══════════════════════════════════════════

ALL_COVERAGES = ["三者险", "车损险", "车上人员", "不计免赔", "自燃险", "涉水险", "划痕险", "医保外用药"]


@router.get("/recommend/claims-simulator", response_class=HTMLResponse)
async def claims_simulator_form(
    request: Request,
    coverage: list[str] = Query([]),
    car_price: float | None = Query(None),
    liability_limit: str = Query("100万"),
):
    """理赔模拟器表单页 — 可从推荐结果页预填参数."""
    return request.app.state.templates.TemplateResponse(
        request,
        "claims_simulator.html",
        {
            "all_coverages": ALL_COVERAGES,
            "preset_coverages": coverage,
            "preset_car_price": car_price,
            "preset_limit": liability_limit,
        },
    )


@router.get("/recommend/claims-simulator/result", response_class=HTMLResponse)
async def claims_simulator_result(
    request: Request,
    accident_type: str = Query(...),
    total_loss: float = Query(..., ge=100),
    car_price: float | None = Query(None),
    liability_limit: str = Query("100万"),
    coverage: list[str] = Query([]),
):
    """理赔模拟结果 — HTMX 局部更新."""
    simulations = simulate_scenarios(
        accident_type=accident_type,
        total_loss=total_loss,
        car_price=car_price,
        coverage_types=coverage,
        liability_limit=liability_limit,
    )

    return request.app.state.templates.TemplateResponse(
        request,
        "partials/claims_result.html",
        {
            "accident_label": ACCIDENT_LABELS.get(accident_type, accident_type),
            "total_loss": total_loss,
            "simulations": simulations,
        },
    )


# ═══════════════════════════════════════════
# 分享链接
# ═══════════════════════════════════════════

@router.get("/recommend/share/{share_id}", response_class=HTMLResponse)
async def load_shared_recommendation(request: Request, share_id: str):
    """加载分享的推荐方案."""
    db = get_db()
    row = db.execute(
        "SELECT * FROM recommendation_history WHERE share_id = ?",
        (share_id,),
    ).fetchone()

    if row is None:
        db.close()
        return HTMLResponse(
            "<h2>方案不存在或已过期</h2><p><a href='/recommend'>创建新方案</a></p>",
            status_code=404,
        )

    # 解析存储的 profile 数据
    profile_data = json.loads(row["profile_json"])
    created_at = row["created_at"]

    # 重新运行推荐引擎（用存储的参数 + 新鲜数据）
    city_row = db.execute(
        "SELECT tier, region FROM city_tiers WHERE name = ?",
        (profile_data.get("city", ""),),
    ).fetchone()
    city_tier = city_row["tier"] if city_row else "tier_3"
    region = city_row["region"] if city_row else "other"

    profile = UserProfile(
        car_age=profile_data.get("car_age", 3),
        city=profile_data.get("city", ""),
        annual_mileage=profile_data.get("annual_mileage", 15000),
        accident_history_3yr=profile_data.get("accident_history", 0),
        budget=profile_data.get("budget", 4000),
        car_price=profile_data.get("car_price"),
    )
    profile.derive(tier=city_tier, region=region)

    engine = RecommendationEngine()
    result = engine.evaluate(profile)

    optimizer = BudgetOptimizer(db)
    allocation = optimizer.allocate(profile, result, vehicle_type_id=1)

    selected_types = [c["coverage_type"] for c in allocation.coverages_in_budget]
    scorer = CompanyScorer(db)
    companies = scorer.score_companies(1, selected_types, profile_data.get("car_price"))

    for opt in result.optional:
        est = optimizer._estimate_premium(opt.coverage_type, opt.liability_limit, profile_data.get("car_price"))
        opt.estimated_premium = est if est else 0

    # 计算天数差
    try:
        created_dt = datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S")
        days_ago = (datetime.now() - created_dt).days
    except Exception:
        days_ago = 0

    # 构建比价查询
    from urllib.parse import urlencode
    coverage_params = [(("coverage", c)) for c in selected_types]
    coverage_query = urlencode(coverage_params)
    if profile_data.get("car_price"):
        coverage_query += f"&car_price={profile_data.get('car_price')}"

    db.close()

    return request.app.state.templates.TemplateResponse(
        request,
        "recommend_result.html",
        {
            "profile": profile,
            "result": result,
            "allocation": allocation,
            "companies": companies,
            "car_price": profile_data.get("car_price"),
            "selected_types": selected_types,
            "coverage_query": coverage_query,
            "share_id": share_id,
            "is_shared": True,
            "days_ago": days_ago,
        },
    )
