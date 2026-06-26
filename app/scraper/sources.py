"""爬虫数据源 — 各平台采集器注册."""

from app.scraper.base import ScraperBase


class PlaceholderSource(ScraperBase):
    """占位数据源 — 后续替换为实际保险平台爬虫."""

    async def fetch_rates(self, client) -> list[dict]:
        """获取费率数据。当前返回空，实际数据来自 seed."""
        return []


# 数据源注册表 — 后续在此添加实际数据源
SOURCES = {
    "placeholder": PlaceholderSource(),
}
