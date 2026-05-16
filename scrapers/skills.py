"""スキル一覧をスクレイピング

- /ja/data/skills は <h3>カテゴリ + <table> の繰り返し
- 各行は tr > td(名前+リンク) + td(説明)
- maxLv は一覧にないので MVP は 0 仮置き
"""
from bs4 import BeautifulSoup

from scrapers._common import (
    fetch_html, list_url, absolute_url, slug_from_href,
    print_counter, print_sample_table,
)

LIST_URL = list_url("skills")

TYPE_KEYWORDS = {
    "防具": "防具",
    "武器": "武器",
    "シリーズ": "シリーズ",
    "グループ": "グループ",
}


def _classify(h3_text: str) -> str:
    for kw, t in TYPE_KEYWORDS.items():
        if kw in h3_text:
            return t
    return "防具"


def scrape() -> list[dict]:
    html = fetch_html(LIST_URL)
    soup = BeautifulSoup(html, "html.parser")

    results: list[dict] = []
    current_type = "防具"
    for el in soup.select("h3, table tbody tr"):
        if el.name == "h3":
            current_type = _classify(el.get_text(strip=True))
            continue

        cells = el.select("td")
        if len(cells) < 2:
            continue

        a = cells[0].select_one("a")
        if not a:
            continue
        name = (a.select_one("span") or a).get_text(strip=True)
        href = a.get("href", "")
        slug = slug_from_href(href) if href else name

        desc = (cells[1].select_one("span") or cells[1]).get_text(strip=True)

        results.append({
            "id": slug,
            "name": name,
            "maxLv": 0,
            "description": desc,
            "type": current_type,
            "detailUrl": absolute_url(href) if href else "",
        })
    return results


if __name__ == "__main__":
    data = scrape()
    print(f"取得件数: {len(data)}")
    print_counter(data, "type", "タイプ別")
    print()
    print_sample_table(data, columns=["name", "type", "description"], n=10)