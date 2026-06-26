"""数据管理路由."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from app.database import get_db
from app.scraper.sources import SOURCES

router = APIRouter()


@router.get("/admin/scrape", response_class=HTMLResponse)
async def admin_page(request: Request):
    db = get_db()
    stats = {
        "companies": db.execute(
            "SELECT COUNT(*) FROM insurance_companies"
        ).fetchone()[0],
        "vehicle_types": db.execute(
            "SELECT COUNT(*) FROM vehicle_types"
        ).fetchone()[0],
        "compulsory": db.execute(
            "SELECT COUNT(*) FROM compulsory_base_rates"
        ).fetchone()[0],
        "commercial": db.execute(
            "SELECT COUNT(*) FROM commercial_plans"
        ).fetchone()[0],
    }
    db.close()

    sources = [
        {"name": name, "status": "就绪", "last_run": None}
        for name in SOURCES
    ]

    return request.app.state.templates.TemplateResponse(
        request,
        "admin.html",
        {
            "stats": stats,
            "sources": sources,
        },
    )
