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

        CREATE TABLE IF NOT EXISTS city_tiers (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            name    TEXT NOT NULL UNIQUE,
            tier    TEXT NOT NULL,
            region  TEXT NOT NULL DEFAULT '其他'
        );

        CREATE TABLE IF NOT EXISTS recommendation_history (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            profile_json    TEXT NOT NULL,
            result_json     TEXT NOT NULL,
            selected_plan   TEXT,
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        );
    """)
    conn.commit()

    # 迁移：为已有 recommendation_history 表添加 share_id 列
    try:
        conn.execute(
            "ALTER TABLE recommendation_history ADD COLUMN share_id TEXT UNIQUE"
        )
        conn.commit()
    except Exception:
        pass  # 列已存在或表尚不存在

    from app.seed import seed_if_empty
    seed_if_empty(conn)
    conn.close()
