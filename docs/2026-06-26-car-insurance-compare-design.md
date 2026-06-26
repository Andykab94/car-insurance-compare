# 车险对比工具 — 设计文档

**日期**: 2026-06-26
**状态**: 已确认

---

## 一、产品概述

中国大陆车险在线对比工具。用户输入车型和险种需求，系统展示各保险公司的交强险+商业险报价对比。

**当前阶段**: MVP（命令行/轻量Web，面向技术用户）
**后续阶段**: Web版普通车主自助对比

---

## 二、核心约束

1. **法律风险**: 只爬取公开产品信息，不涉及个人信息、不登录、不绕过认证
2. **技术风险**: 遵守 robots.txt，请求延迟 2-5 秒，透明 User-Agent
3. **个人使用为主**: MVP不商业化

---

## 三、技术选型

| 层 | 选型 | 理由 |
|----|------|------|
| Web框架 | FastAPI | 异步、自动文档、Python 3.12 |
| 模板 | Jinja2 + HTMX | 极简交互，无需写JS |
| CSS | Pico.css (CDN) | classless，写HTML就自动好看 |
| 数据库 | SQLite + sqlite3原生 | 5张表，零配置 |
| 爬虫 | httpx + selectolax | 异步、快、轻 |
| 包管理 | uv | 用户已安装 |

---

## 四、数据库表（SQLite）

```
insurance_companies     — 保险公司（人保、平安、太保...）
vehicle_types           — 车型分类
compulsory_base_rates   — 交强险基准费率
commercial_plans        — 商业险方案（各公司差异）
comparison_history      — 用户对比记录
```

---

## 五、API路由

```
Web页面:
  GET  /                   首页（车型选择 + 险种勾选 + 对比入口）
  GET  /compare            对比结果表格
  GET  /admin/scrape       数据管理（手动触发爬虫）

API（HTMX）:
  GET  /api/vehicle-types  车型列表
  GET  /api/companies      公司列表
  POST /api/compare        提交参数 → 返回对比数据
```

---

## 六、爬虫安全机制

- robots.txt 缓存检查
- 请求间隔 2-5 秒随机
- UA: "CarInsBot/1.0 (public data research)"
- 最大重试 3 次
- 超时 30 秒

---

## 七、项目结构

```
car-insurance-compare/
├── app/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── routes/
│   │   ├── home.py
│   │   ├── compare.py
│   │   └── data_mgmt.py
│   ├── scraper/
│   │   ├── base.py
│   │   ├── sources.py
│   │   └── parser.py
│   ├── templates/
│   │   ├── base.html
│   │   ├── index.html
│   │   └── compare.html
│   └── static/
│       └── style.css
├── tests/
├── data/
│   └── insurance.db
├── requirements.txt
├── pyproject.toml
└── README.md
```

---

## 八、实施优先级

1. P0: 项目骨架 + 数据库初始化
2. P1: 爬虫框架 + 第一个数据源
3. P2: Web页面 + 对比逻辑
4. P3: 测试 + 文档
