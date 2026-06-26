"""首页路由."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from app.database import get_db

router = APIRouter()

ALL_COVERAGES = ["三者险", "车损险", "车上人员"]


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    db = get_db()
    vehicle_types = db.execute(
        "SELECT id, category FROM vehicle_types ORDER BY id"
    ).fetchall()
    db.close()
    return request.app.state.templates.TemplateResponse(
        request,
        "index.html",
        {
            "vehicle_types": vehicle_types,
            "all_coverages": ALL_COVERAGES,
        },
    )
