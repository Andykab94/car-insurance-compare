"""车险对比工具 — FastAPI 入口."""

from pathlib import Path
from fastapi import FastAPI
from starlette.templating import Jinja2Templates

from app.database import init_db
from app.routes import home, compare, data_mgmt, recommend

# 初始化数据库（首次运行自动创建表+种子数据）
init_db()

app = FastAPI(title="车险对比工具", version="0.1.0")

# 模板引擎
templates_dir = Path(__file__).parent / "templates"
app.state.templates = Jinja2Templates(directory=str(templates_dir))

# 路由注册
app.include_router(home.router)
app.include_router(compare.router)
app.include_router(data_mgmt.router)
app.include_router(recommend.router)
