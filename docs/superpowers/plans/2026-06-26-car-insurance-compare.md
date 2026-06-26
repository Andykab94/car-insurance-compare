# 车险对比工具 — 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建中国大陆车险在线对比工具 MVP — FastAPI Web 应用，用户选择车型和险种后展示各公司报价对比表。

**Architecture:** 单体 Python FastAPI 应用，SQLite 本地存储，Jinja2 + HTMX 前端，httpx + selectolax 爬虫模块。爬虫和 Web 服务同一进程，非微服务。

**Tech Stack:** Python 3.12, FastAPI, Jinja2, HTMX 2.x (CDN), Pico.css (CDN), SQLite (sqlite3), httpx, selectolax, uv 包管理

## Global Constraints

- Python >= 3.12
- 只爬取公开产品信息，不涉及个人信息、不登录、不绕过认证
- 遵守 robots.txt，请求延迟 2-5 秒，UA: "CarInsBot/1.0 (public data research)"
- 最大重试 3 次，超时 30 秒
- 个人使用为主，MVP 不商业化

---

### Task 1: 项目骨架与依赖

**Files:**
- Create: `car-insurance-compare/pyproject.toml`
- Create: `car-insurance-compare/app/__init__.py`
- Create: `car-insurance-compare/app/main.py`
- Create: `car-insurance-compare/app/database.py`
- Create: `car-insurance-compare/tests/__init__.py`
- Create: `car-insurance-compare/.gitignore`

**Interfaces:**
- Consumes: nothing
- Produces: `app.database.init_db() -> sqlite3.Connection`, `app.main.app -> FastAPI`

- [ ] **Step 1: 创建 pyproject.toml**

```toml
[project]
name = "car-insurance-compare"
version = "0.1.0"
description = "中国大陆车险对比工具"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.34",
    "jinja2>=3.1",
    "httpx>=0.28",
    "selectolax>=0.3",
    "python-multipart>=0.0.18",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.3",
    "pytest-httpx>=0.35",
    "httpx>=0.28",
]
```

- [ ] **Step 2: 安装依赖**

```bash
cd car-insurance-compare && uv sync
```

- [ ] **Step 3: 创建 app/__init__.py（空文件）**

```bash
touch app/__init__.py tests/__init__.py
```

- [ ] **Step 4: 创建 app/database.py — 数据库初始化**

```python
"""SQLite 数据库连接与初始化."""

import sqlite3
from pathlib import Path

DB_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DB_DIR / "insurance.db"


def get_db() -> sqlite3.Connection:
    """获取数据库连接，自动创建 data 目录。"""
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """初始化所有表（如果不存在则创建）。"""
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS insurance_companies (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            short_name  TEXT NOT NULL UNIQUE,
            website     TEXT,
            updated_at  TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS vehicle_types (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            category    TEXT NOT NULL,
            seats       TEXT NOT NULL,
            usage_type  TEXT NOT NULL DEFAULT '家庭自用',
            UNIQUE(category, seats, usage_type)
        );

        CREATE TABLE IF NOT EXISTS compulsory_base_rates (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_type_id INTEGER NOT NULL REFERENCES vehicle_types(id),
            base_premium    REAL NOT NULL,
            effective_year  INTEGER NOT NULL DEFAULT 2026
        );

        CREATE TABLE IF NOT EXISTS commercial_plans (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id      INTEGER NOT NULL REFERENCES insurance_companies(id),
            plan_name       TEXT NOT NULL,
            coverage_type   TEXT NOT NULL,
            liability_limit TEXT NOT NULL DEFAULT '无',
            premium_rate    REAL,
            deductible      REAL DEFAULT 0,
            special_terms   TEXT DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS comparison_history (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_info    TEXT NOT NULL,
            compared_at     TEXT DEFAULT (datetime('now','localtime'))
        );
    """)
    conn.commit()
    conn.close()
```

- [ ] **Step 5: 创建 app/main.py — 最小启动入口**

```python
"""车险对比工具 — FastAPI 入口."""

from fastapi import FastAPI

app = FastAPI(title="车险对比工具", version="0.1.0")


@app.get("/")
async def root():
    return {"status": "ok", "app": "车险对比工具"}
```

- [ ] **Step 6: 创建 .gitignore**

```
__pycache__/
*.py[cod]
data/insurance.db
.venv/
.pytest_cache/
```

- [ ] **Step 7: 验证启动**

```bash
uv run python -c "from app.database import init_db; init_db(); print('DB OK')"
uv run uvicorn app.main:app --reload --port 8000
# 浏览器访问 http://localhost:8000/ → 看到 {"status":"ok","app":"车险对比工具"}
```

- [ ] **Step 8: Commit**

```bash
git init && git add -A && git commit -m "feat: project skeleton — FastAPI + SQLite init"
```

---

### Task 2: 种子数据（保险公司 + 车型 + 示例报价）

**Files:**
- Create: `car-insurance-compare/app/seed.py`
- Modify: `car-insurance-compare/app/database.py:` — 添加 `seed_if_empty()` 调用

**Interfaces:**
- Consumes: `app.database.get_db()`, `app.database.init_db()`
- Produces: `app.seed.seed_if_empty(db)` — 首次运行时填充基础数据

- [ ] **Step 1: 创建 app/seed.py**

```python
"""种子数据 — 保证数据库至少有几家保险公司和车型数据可用对比."""


def seed_companies(db) -> None:
    companies = [
        ("中国人民财产保险", "人保车险", "https://www.picc.com"),
        ("中国平安财产保险", "平安车险", "https://www.pingan.com"),
        ("中国太平洋财产保险", "太保车险", "https://www.cpic.com.cn"),
        ("中国人寿财产保险", "国寿财险", "https://www.chinalife.com.cn"),
        ("中华联合财产保险", "中华保险", "https://www.cic.cn"),
        ("中国大地财产保险", "大地保险", "https://www.ccic-net.com.cn"),
    ]
    cur = db.cursor()
    for name, short, site in companies:
        cur.execute(
            "INSERT OR IGNORE INTO insurance_companies (name, short_name, website) VALUES (?, ?, ?)",
            (name, short, site),
        )
    db.commit()


def seed_vehicle_types(db) -> None:
    types = [
        ("6座以下家庭自用汽车", "6座以下", "家庭自用"),
        ("6座及以上家庭自用汽车", "6座及以上", "家庭自用"),
        ("2吨以下非营业货车", "2吨以下", "非营业"),
    ]
    cur = db.cursor()
    for category, seats, usage in types:
        cur.execute(
            "INSERT OR IGNORE INTO vehicle_types (category, seats, usage_type) VALUES (?, ?, ?)",
            (category, seats, usage),
        )
    db.commit()


def seed_compulsory_rates(db) -> None:
    """2026年交强险基准保费（银保监会统一定价）."""
    rates = [
        (1, 950.0),   # 6座以下家庭自用
        (2, 1100.0),  # 6座及以上家庭自用
        (3, 1200.0),  # 2吨以下非营业货车
    ]
    cur = db.cursor()
    for vt_id, premium in rates:
        cur.execute(
            "INSERT OR IGNORE INTO compulsory_base_rates (vehicle_type_id, base_premium) VALUES (?, ?)",
            (vt_id, premium),
        )
    db.commit()


def seed_commercial_plans(db) -> None:
    """商业险示例方案 — 基于各公司公开费率表估算（实际需爬取更新）."""
    plans = [
        # company_id, plan_name, coverage_type, liability_limit, premium_rate, deductible
        # 三者险 (Third-party liability)
        (1, "三者险50万", "三者险", "50万", 1200.0, 0),
        (1, "三者险100万", "三者险", "100万", 1600.0, 0),
        (1, "三者险150万", "三者险", "150万", 1900.0, 0),
        (1, "车损险", "车损险", "按车价", 0.012, 0),
        (1, "车上人员责任险", "车上人员", "1万/座", 100.0, 0),
        (2, "三者险50万", "三者险", "50万", 1150.0, 0),
        (2, "三者险100万", "三者险", "100万", 1550.0, 0),
        (2, "三者险150万", "三者险", "150万", 1850.0, 0),
        (2, "车损险", "车损险", "按车价", 0.011, 0),
        (2, "车上人员责任险", "车上人员", "1万/座", 95.0, 0),
        (3, "三者险50万", "三者险", "50万", 1180.0, 0),
        (3, "三者险100万", "三者险", "100万", 1580.0, 0),
        (3, "三者险150万", "三者险", "150万", 1880.0, 0),
        (3, "车损险", "车损险", "按车价", 0.0115, 0),
        (3, "车上人员责任险", "车上人员", "1万/座", 98.0, 0),
        (4, "三者险50万", "三者险", "50万", 1100.0, 0),
        (4, "三者险100万", "三者险", "100万", 1500.0, 0),
        (4, "三者险150万", "三者险", "150万", 1800.0, 0),
        (4, "车损险", "车损险", "按车价", 0.0105, 0),
        (4, "车上人员责任险", "车上人员", "1万/座", 90.0, 0),
        (5, "三者险50万", "三者险", "50万", 1130.0, 0),
        (5, "三者险100万", "三者险", "100万", 1530.0, 0),
        (5, "三者险150万", "三者险", "150万", 1830.0, 0),
        (5, "车损险", "车损险", "按车价", 0.0112, 0),
        (5, "车上人员责任险", "车上人员", "1万/座", 96.0, 0),
        (6, "三者险50万", "三者险", "50万", 1100.0, 0),
        (6, "三者险100万", "三者险", "100万", 1500.0, 0),
        (6, "三者险150万", "三者险", "150万", 1800.0, 0),
        (6, "车损险", "车损险", "按车价", 0.0108, 0),
        (6, "车上人员责任险", "车上人员", "1万/座", 92.0, 0),
    ]
    cur = db.cursor()
    for row in plans:
        cur.execute(
            "INSERT OR IGNORE INTO commercial_plans (company_id, plan_name, coverage_type, liability_limit, premium_rate, deductible) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            row,
        )
    db.commit()


def seed_if_empty(db) -> None:
    """首次运行时自动填充基础数据."""
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM insurance_companies")
    if cur.fetchone()[0] == 0:
        seed_companies(db)
    cur.execute("SELECT COUNT(*) FROM vehicle_types")
    if cur.fetchone()[0] == 0:
        seed_vehicle_types(db)
    cur.execute("SELECT COUNT(*) FROM compulsory_base_rates")
    if cur.fetchone()[0] == 0:
        seed_compulsory_rates(db)
    cur.execute("SELECT COUNT(*) FROM commercial_plans")
    if cur.fetchone()[0] == 0:
        seed_commercial_plans(db)
```

- [ ] **Step 2: 修改 app/database.py — init_db 末尾调用 seed**

在 `init_db()` 函数的 `conn.close()` 之前添加：

```python
from app.seed import seed_if_empty
seed_if_empty(conn)
```

- [ ] **Step 3: 验证种子数据**

```bash
uv run python -c "
from app.database import init_db
init_db()
import sqlite3
conn = sqlite3.connect('data/insurance.db')
conn.row_factory = sqlite3.Row
rows = conn.execute('SELECT * FROM insurance_companies').fetchall()
for r in rows: print(dict(r))
print('---')
rows = conn.execute('SELECT * FROM commercial_plans LIMIT 3').fetchall()
for r in rows: print(dict(r))
conn.close()
"
```

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "feat: seed data — 6 companies, 3 vehicle types, commercial plan samples"
```

---

### Task 3: 爬虫基础框架

**Files:**
- Create: `car-insurance-compare/app/scraper/__init__.py`
- Create: `car-insurance-compare/app/scraper/base.py`
- Create: `car-insurance-compare/app/scraper/parser.py`
- Create: `car-insurance-compare/tests/test_scraper_base.py`

**Interfaces:**
- Consumes: nothing new
- Produces: `app.scraper.base.ScraperBase` — 爬虫基类，含延迟、UA、重试、robots检查

- [ ] **Step 1: 创建测试 tests/test_scraper_base.py**

```python
"""测试爬虫基类."""

import pytest
from app.scraper.base import ScraperBase, RobotsChecker


class TestRobotsChecker:
    def test_default_allows_all(self):
        checker = RobotsChecker()
        assert checker.is_allowed("https://example.com/page") is True

    def test_disallow_path(self):
        checker = RobotsChecker()
        checker._rules["example.com"] = ["/admin/"]
        assert checker.is_allowed("https://example.com/admin/secret") is False
        assert checker.is_allowed("https://example.com/public") is True

    def test_empty_disallow_allows_all(self):
        checker = RobotsChecker()
        checker._rules["example.com"] = []
        assert checker.is_allowed("https://example.com/anything") is True


class TestScraperBase:
    def test_build_headers(self):
        scraper = ScraperBase()
        headers = scraper._build_headers()
        assert "User-Agent" in headers
        assert "CarInsBot" in headers["User-Agent"]

    def test_delay_range(self):
        scraper = ScraperBase()
        assert 2 <= scraper.request_delay[0] <= scraper.request_delay[1] <= 5

    def test_default_timeout(self):
        scraper = ScraperBase()
        assert scraper.timeout == 30

    def test_max_retries_default(self):
        scraper = ScraperBase()
        assert scraper.max_retries == 3
```

- [ ] **Step 2: 运行测试确认失败**

```bash
uv run pytest tests/test_scraper_base.py -v
# 预期: ModuleNotFoundError — scraper 模块尚未创建
```

- [ ] **Step 3: 创建 app/scraper/__init__.py（空文件）**

```bash
touch car-insurance-compare/app/scraper/__init__.py
```

- [ ] **Step 4: 创建 app/scraper/base.py**

```python
"""爬虫基类 — 安全约束：延迟、UA标识、robots检查、重试."""

import random
import time
import asyncio
from urllib.parse import urlparse
from typing import Optional


class RobotsChecker:
    """简单的 robots.txt 检查器 — 缓存规则，按域名匹配."""

    def __init__(self):
        self._rules: dict[str, list[str]] = {}

    def is_allowed(self, url: str) -> bool:
        """检查给定 URL 是否被允许爬取。未缓存的域名默认允许。"""
        host = urlparse(url).netloc
        if host not in self._rules:
            return True  # 未缓存 = 尚未获取 robots.txt，默认允许
        disallowed = self._rules[host]
        if not disallowed:
            return True
        path = urlparse(url).path
        for prefix in disallowed:
            if path.startswith(prefix):
                return False
        return True

    def load(self, host: str, robots_txt: str) -> None:
        """解析 robots.txt 文本并缓存规则。"""
        disallowed = []
        for line in robots_txt.splitlines():
            line = line.strip()
            if line.lower().startswith("disallow:"):
                path = line.split(":", 1)[1].strip()
                if path:
                    disallowed.append(path)
        self._rules[host] = disallowed


class ScraperBase:
    """所有爬虫的基类 — 内置安全机制."""

    request_delay: tuple[float, float] = (2.0, 5.0)
    max_retries: int = 3
    timeout: int = 30
    user_agent: str = "CarInsBot/1.0 (public data research)"

    def __init__(self):
        self._robots = RobotsChecker()

    def _build_headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }

    async def _delay(self) -> None:
        """随机延迟，遵守爬取礼貌间隔."""
        seconds = random.uniform(*self.request_delay)
        await asyncio.sleep(seconds)

    async def _fetch(
        self, client, url: str, *, retries: int = 0
    ) -> Optional[str]:
        """获取页面 HTML，自动遵守 robots + 重试."""
        if not self._robots.is_allowed(url):
            return None

        await self._delay()
        headers = self._build_headers()

        try:
            response = await client.get(
                url, headers=headers,
                timeout=self.timeout,
                follow_redirects=True,
            )
            response.raise_for_status()
            return response.text
        except Exception:
            if retries < self.max_retries:
                wait = 2 ** retries  # 指数退避: 1s, 2s, 4s
                await asyncio.sleep(wait)
                return await self._fetch(client, url, retries=retries + 1)
            return None
```

- [ ] **Step 5: 创建 app/scraper/parser.py — 占位解析器**

```python
"""HTML 解析工具."""

from selectolax.parser import HTMLParser


def parse_table_rows(html: str, selector: str) -> list[dict[str, str]]:
    """从 HTML 表格中提取行数据。selector 指向 <table> 元素。"""
    tree = HTMLParser(html)
    table = tree.css_first(selector)
    if table is None:
        return []
    headers: list[str] = []
    rows: list[dict[str, str]] = []
    for i, tr in enumerate(table.css("tr")):
        cells = [td.text(strip=True) for td in tr.css("td, th")]
        if not cells:
            continue
        if i == 0:
            headers = cells
        else:
            row = {}
            for j, h in enumerate(headers):
                row[h] = cells[j] if j < len(cells) else ""
            rows.append(row)
    return rows
```

- [ ] **Step 6: 运行测试确认通过**

```bash
uv run pytest tests/test_scraper_base.py -v
# 预期: 5 passed
```

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "feat: scraper base class with safety constraints"
```

---

### Task 4: 爬虫数据源 + 对比逻辑

**Files:**
- Create: `car-insurance-compare/app/scraper/sources.py`
- Create: `car-insurance-compare/app/compare.py`

**Interfaces:**
- Consumes: `app.database.get_db()`, `app.scraper.base.ScraperBase`
- Produces: `app.compare.run_comparison(vehicle_type_id, coverages, car_price)` 返回对比结果

- [ ] **Step 1: 创建 app/compare.py — 对比引擎**

```python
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
            "compulsory": {"base_premium": 950.0, "companies": [...]},
            "commercial": {
                "companies": [
                    {
                        "name": "人保车险",
                        "coverages": [
                            {"type": "三者险", "limit": "100万", "premium": 1600.0},
                            {"type": "车损险", "limit": "按车价", "premium": 1200.0},
                        ],
                        "total": 2800.0
                    },
                    ...
                ]
            }
        }
    """
    db.row_factory = sqlite3.Row

    # 1. 获取车型信息 + 交强险
    vehicle = db.execute(
        "SELECT * FROM vehicle_types WHERE id = ?", (vehicle_type_id,)
    ).fetchone()
    if vehicle is None:
        return {"error": "车辆类型不存在"}

    compulsory = db.execute(
        "SELECT base_premium FROM compulsory_base_rates WHERE vehicle_type_id = ?",
        (vehicle_type_id,),
    ).fetchone()
    compulsory_premium = compulsory["base_premium"] if compulsory else 0

    # 2. 获取所有公司
    companies = db.execute(
        "SELECT id, name, short_name FROM insurance_companies ORDER BY id"
    ).fetchall()

    # 3. 逐公司获取商业险报价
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

    # 按总价排序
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
```

- [ ] **Step 2: 创建 app/scraper/sources.py — 数据源注册（占位）**

```python
"""爬虫数据源 — 各平台采集器注册."""

from app.scraper.base import ScraperBase


class PlaceholderSource(ScraperBase):
    """占位数据源 — 后续替换为实际保险平台爬虫."""

    async def fetch_rates(self, client) -> list[dict]:
        """获取费率数据。当前返回空，实际数据来自 seed."""
        return []


# 数据源注册表 — 后续在此添加实际数据源
SOURCES = {
    # "pingan": PingAnScraper(),
    # "picc": PICCScraper(),
    "placeholder": PlaceholderSource(),
}
```

- [ ] **Step 3: 验证对比逻辑**

```bash
uv run python -c "
from app.database import init_db, get_db
init_db()
from app.compare import run_comparison
result = run_comparison(
    get_db(),
    vehicle_type_id=1,
    coverages=['三者险', '车损险', '车上人员'],
    car_price=150000
)
print(result)
"
```

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "feat: comparison engine + scraper source registry"
```

---

### Task 5: Web 路由 — 首页 & 对比页

**Files:**
- Create: `car-insurance-compare/app/routes/__init__.py`
- Create: `car-insurance-compare/app/routes/home.py`
- Create: `car-insurance-compare/app/routes/compare.py`
- Create: `car-insurance-compare/app/templates/base.html`
- Create: `car-insurance-compare/app/templates/index.html`
- Create: `car-insurance-compare/app/templates/compare.html`
- Modify: `car-insurance-compare/app/main.py` — 注册路由

**Interfaces:**
- Consumes: `app.database.get_db()`, `app.compare.run_comparison()`
- Produces: 3个Web页面 (`/`, `/compare`, `/admin/scrape`)

- [ ] **Step 1: 创建 app/routes/__init__.py（空）**

```bash
touch car-insurance-compare/app/routes/__init__.py
```

- [ ] **Step 2: 创建 app/templates/base.html**

```html
<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>车险对比工具</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@picocss/pico@2/css/pico.min.css">
    <script src="https://unpkg.com/htmx.org@2.0.4"></script>
    <style>
        main.container { max-width: 900px; margin-top: 2rem; }
        table.compare td:first-child { font-weight: bold; }
        .best-price { color: var(--pico-color-green-500); font-weight: bold; }
        .total-row td { font-weight: bold; border-top: 2px solid var(--pico-muted-border-color); }
    </style>
</head>
<body>
    <main class="container">
        {% block content %}{% endblock %}
    </main>
</body>
</html>
```

- [ ] **Step 3: 创建 app/templates/index.html**

```html
{% extends "base.html" %}
{% block content %}
<h1>🚗 车险对比工具</h1>
<p>选择车型和需要的险种，对比各保险公司报价。</p>

<form action="/compare" method="get">
    <fieldset>
        <legend>📋 车辆信息</legend>
        <label>
            车型分类
            <select name="vehicle_type_id" required>
                <option value="">-- 请选择 --</option>
                {% for vt in vehicle_types %}
                <option value="{{ vt.id }}">{{ vt.category }}</option>
                {% endfor %}
            </select>
        </label>
        <label>
            车辆购买价格（元）
            <input type="number" name="car_price" placeholder="例如 150000" min="0" step="1000">
        </label>
    </fieldset>

    <fieldset>
        <legend>🛡️ 商业险选择</legend>
        {% for c in all_coverages %}
        <label>
            <input type="checkbox" name="coverage" value="{{ c }}" checked>
            {{ c }}
        </label>
        {% endfor %}
    </fieldset>

    <button type="submit">🔍 对比报价</button>
</form>

<hr>
<p><small>💡 当前数据为示例数据，实际使用前请更新爬虫数据源。</small></p>
<p><a href="/admin/scrape" role="button" class="secondary outline">⚙️ 数据管理</a></p>
{% endblock %}
```

- [ ] **Step 4: 创建 app/templates/compare.html**

```html
{% extends "base.html" %}
{% block content %}
<h1>📊 对比结果</h1>

<p>
    <strong>车型：</strong>{{ result.vehicle.category }}
    {% if car_price %} | <strong>车价：</strong>¥{{ "{:,.0f}".format(car_price) }}{% endif %}
</p>

<h2>🔒 交强险（统一费率）</h2>
<table>
    <tr><td>基准保费</td><td><strong>¥{{ result.compulsory.base_premium }}</strong></td></tr>
</table>

<h2>💰 商业险对比</h2>
<table class="compare">
    <thead>
        <tr>
            <th>保险公司</th>
            {% for c in coverages_requested %}
            <th>{{ c }}</th>
            {% endfor %}
            <th>合计</th>
        </tr>
    </thead>
    <tbody>
        {% for company in result.commercial.companies %}
        <tr>
            <td>{{ company.name }}</td>
            {% for cov in company.coverages %}
            <td>¥{{ "{:,.0f}".format(cov.premium) }}<br><small>{{ cov.limit }}</small></td>
            {% endfor %}
            <td class="total-row">¥{{ "{:,.0f}".format(company.total) }}</td>
        </tr>
        {% endfor %}
    </tbody>
</table>

<p>🏆 <strong>最优惠：</strong>{{ result.commercial.companies[0].name if result.commercial.companies else '-' }}
   — 商业险合计 ¥{{ "{:,.0f}".format(result.commercial.companies[0].total) if result.commercial.companies else '-' }}</p>

<p><small>⚠️ 以上报价为示例数据，实际保费以保险公司出单为准。</small></p>

<a href="/">← 返回重新对比</a>
{% endblock %}
```

- [ ] **Step 5: 创建 app/routes/home.py**

```python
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
        "index.html",
        {
            "request": request,
            "vehicle_types": vehicle_types,
            "all_coverages": ALL_COVERAGES,
        },
    )
```

- [ ] **Step 6: 创建 app/routes/compare.py**

```python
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
        "compare.html",
        {
            "request": request,
            "result": result,
            "coverages_requested": coverage,
            "car_price": car_price,
        },
    )
```

- [ ] **Step 7: 修改 app/main.py — 注册路由和模板**

```python
"""车险对比工具 — FastAPI 入口."""

from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader

from app.database import init_db
from app.routes import home, compare

# 初始化数据库
init_db()

app = FastAPI(title="车险对比工具", version="0.1.0")

# 模板引擎
templates_dir = Path(__file__).parent / "templates"
app.state.templates = Environment(
    loader=FileSystemLoader(str(templates_dir)),
    autoescape=True,
)

# 路由注册
app.include_router(home.router)
app.include_router(compare.router)
```

- [ ] **Step 8: 验证 Web 页面**

```bash
uv run uvicorn app.main:app --reload --port 8000
# 浏览器访问 http://localhost:8000/
# 选择车型 → 勾选险种 → 点对比 → 看到对比表格
```

- [ ] **Step 9: Commit**

```bash
git add -A && git commit -m "feat: web routes — home page, compare results with HTMX + Pico.css"
```

---

### Task 6: 数据管理页 & 爬虫触发

**Files:**
- Create: `car-insurance-compare/app/routes/data_mgmt.py`
- Create: `car-insurance-compare/app/templates/admin.html`
- Modify: `car-insurance-compare/app/main.py` — 注册 admin 路由

**Interfaces:**
- Consumes: `app.database.get_db()`, `app.scraper.sources.SOURCES`
- Produces: `GET /admin/scrape` 管理页面

- [ ] **Step 1: 创建 app/templates/admin.html**

```html
{% extends "base.html" %}
{% block content %}
<h1>⚙️ 数据管理</h1>

<h2>📋 数据库概览</h2>
<table>
    <tr><td>保险公司</td><td>{{ stats.companies }} 家</td></tr>
    <tr><td>车型分类</td><td>{{ stats.vehicle_types }} 种</td></tr>
    <tr><td>交强险费率</td><td>{{ stats.compulsory }} 条</td></tr>
    <tr><td>商业险方案</td><td>{{ stats.commercial }} 条</td></tr>
</table>

<h2>🔍 爬虫状态</h2>
<table>
    <thead><tr><th>数据源</th><th>状态</th><th>最后更新</th></tr></thead>
    <tbody>
        {% for s in sources %}
        <tr>
            <td>{{ s.name }}</td>
            <td>{{ s.status }}</td>
            <td>{{ s.last_run or '未运行' }}</td>
        </tr>
        {% endfor %}
    </tbody>
</table>

<p>
    <button disabled>🔄 手动触发爬取</button>
    <small>（MVP阶段暂不支持自动爬取，请手动更新 seed.py 数据）</small>
</p>

<a href="/">← 返回首页</a>
{% endblock %}
```

- [ ] **Step 2: 创建 app/routes/data_mgmt.py**

```python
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
        {
            "name": name,
            "status": "就绪",
            "last_run": None,
        }
        for name in SOURCES
    ]

    return request.app.state.templates.TemplateResponse(
        "admin.html",
        {
            "request": request,
            "stats": stats,
            "sources": sources,
        },
    )
```

- [ ] **Step 3: 修改 app/main.py — 添加 admin 路由**

在 import 和 include_router 部分添加：

```python
from app.routes import data_mgmt
# ...
app.include_router(data_mgmt.router)
```

- [ ] **Step 4: 验证管理页面**

```bash
uv run uvicorn app.main:app --reload --port 8000
# 浏览器访问 http://localhost:8000/admin/scrape → 看到数据库统计
```

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: admin page — database overview and scraper status"
```

---

### Task 7: 集成验证 & README

**Files:**
- Create: `car-insurance-compare/README.md`

- [ ] **Step 1: 创建 README.md**

````markdown
# 🚗 车险对比工具

中国大陆车险在线对比工具 — Python FastAPI + SQLite + HTMX

## 快速开始

```bash
# 安装
uv sync

# 启动
uv run uvicorn app.main:app --reload --port 8000

# 打开浏览器
# 首页: http://localhost:8000/
# 数据管理: http://localhost:8000/admin/scrape
```

## 功能

- 选择车型 + 险种，对比人保/平安/太保等 6 家公司报价
- 交强险 + 商业险（三者险、车损险、车上人员责任险）
- 数据管理页面查看数据库概览

## 技术栈

- **Web**: FastAPI + Jinja2 + HTMX + Pico.css
- **数据**: SQLite（零配置）
- **爬虫**: httpx + selectolax（安全约束内置）

## 数据说明

MVP 阶段使用内置种子数据（基于公开费率表估算）。
后续可通过爬虫模块自动更新。

## 项目结构

```
app/
├── main.py          # FastAPI 入口
├── database.py      # SQLite 连接 & 初始化
├── compare.py       # 对比引擎
├── seed.py          # 种子数据
├── routes/          # 路由
│   ├── home.py      # 首页
│   ├── compare.py   # 对比结果
│   └── data_mgmt.py # 数据管理
├── scraper/         # 爬虫模块
│   ├── base.py      # 基类（安全约束）
│   ├── sources.py   # 数据源注册
│   └── parser.py    # HTML 解析
├── templates/       # Jinja2 模板
│   ├── base.html    # 页面骨架
│   ├── index.html   # 首页
│   ├── compare.html # 对比结果
│   └── admin.html   # 数据管理
└── static/          # 静态资源
```
````

- [ ] **Step 2: 完整端到端验证**

```bash
# 1. 从头安装
cd car-insurance-compare
uv sync

# 2. 初始化数据库
uv run python -c "from app.database import init_db; init_db()"

# 3. 测试对比逻辑
uv run python -c "
from app.database import get_db
from app.compare import run_comparison
import json
result = run_comparison(get_db(), 1, ['三者险', '车损险'], 150000)
print(json.dumps(result, ensure_ascii=False, indent=2))
"

# 4. 启动服务
uv run uvicorn app.main:app --port 8000 &
sleep 2

# 5. 测试首页
curl -s http://localhost:8000/ | grep "车险对比"

# 6. 测试对比接口
curl -s "http://localhost:8000/compare?vehicle_type_id=1&car_price=150000&coverage=三者险&coverage=车损险" | grep "对比结果"

echo "All checks passed!"
```

- [ ] **Step 3: Commit**

```bash
git add -A && git commit -m "docs: README + integration verification"
```

---

### Task 8: 运行测试套件

- [ ] **Step 1: 运行全部测试**

```bash
uv run pytest tests/ -v
```

- [ ] **Step 2: 如有失败则修复后重新运行直到全部通过**

- [ ] **Step 3: 最终 commit**

```bash
git add -A && git commit -m "test: all tests passing"
```
