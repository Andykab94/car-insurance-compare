# 🚗 车险对比工具

中国大陆车险在线对比工具 — Python FastAPI + SQLite + HTMX

## 快速开始

```bash
# 安装
uv sync

# 启动
uv run uvicorn app.main:app --reload --port 3000

# 打开浏览器
# 首页: http://localhost:3000/
# 数据管理: http://localhost:3000/admin/scrape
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
