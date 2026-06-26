"""测试爬虫基类."""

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

    def test_load_parses_disallow(self):
        checker = RobotsChecker()
        robots = "User-agent: *\nDisallow: /private/\nDisallow: /tmp/"
        checker.load("example.com", robots)
        assert checker.is_allowed("https://example.com/private/data") is False
        assert checker.is_allowed("https://example.com/public") is True
        assert checker.is_allowed("https://example.com/other/tmp/") is True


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
