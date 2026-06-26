"""爬虫基类 — 安全约束：延迟、UA标识、robots检查、重试."""

import random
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
