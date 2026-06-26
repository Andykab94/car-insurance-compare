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
