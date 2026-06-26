"""对比结果路由."""

from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse
from app.database import get_db
from app.compare import run_comparison

router = APIRouter()


@router.get("/compare", response_class=HTMLResponse)
async def compare(
    request: Request,
    vehicle_type_id: int = Query(...),
    car_price: float | None = Query(None),
    coverage: list[str] = Query(["三者险", "车损险"]),
):
    db = get_db()
    result = run_comparison(
        db,
        vehicle_type_id=vehicle_type_id,
        coverages=coverage,
        car_price=car_price,
    )
    db.close()

    if "error" in result:
        from fastapi.responses import RedirectResponse
        return RedirectResponse("/")

    return request.app.state.templates.TemplateResponse(
        request,
        "compare.html",
        {
            "result": result,
            "coverages_requested": coverage,
            "car_price": car_price,
        },
    )
