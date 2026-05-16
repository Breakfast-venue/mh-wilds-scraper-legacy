"""装飾品一覧をスクレイピング

- 名前: 攻撃珠【1】、攻撃珠Ⅱ【2】 形式
- スキル名: 説明文「〇〇スキルが発動する...」から抽出
- スキルLv: 名前のローマ数字から推定（なし=1、Ⅱ=2、Ⅲ=3）
"""
import re
from bs4 import BeautifulSoup

from scrapers._common import (
    fetch_html, list_url, absolute_url, slug_from_href,
    print_counter, print_sample_table,
)

LIST_URL = list_url("decorations")

ROMAN_TO_LV = {
    "Ⅰ": 1, "Ⅱ": 2, "Ⅲ": 3, "Ⅳ": 4, "Ⅴ": 5,
    "II": 2, "III": 3, "IV": 4, "V": 5,
}
NAME_PATTERN = re.compile(r"^(.+?)([ⅠⅡⅢⅣⅤIVX]*)【(\d+)】\s*$")
# 「装備に装着すると、〇〇スキルが発動する装飾品。」が基本フォーマット。
# 複合珠は「〇〇スキルと△△スキルが発動。」型もあるので、「と」でも終端を受ける。
DESC_SKILL_PATTERN = re.compile(r"装備に装着すると、(.+?)スキル(?:が発動|と)")
DESC_SKILL_FALLBACK = re.compile(r"^(.+?)スキルが発動")


def _parse_name(name: str) -> tuple[int, int]:
    """装飾品名から (skillLv, slotLv) を推定"""
    m = NAME_PATTERN.match(name)
    if not m:
        return 1, 0
    roman = m.group(2).strip()
    slot_lv = int(m.group(3))
    skill_lv = ROMAN_TO_LV.get(roman, 1)
    return skill_lv, slot_lv


def _extract_skill_from_desc(desc: str) -> str | None:
    m = DESC_SKILL_PATTERN.search(desc)
    if m:
        return m.group(1).strip()
    # プレフィックスがない説明文向けフォールバック
    m2 = DESC_SKILL_FALLBACK.search(desc)
    return m2.group(1).strip() if m2 else None


def scrape() -> list[dict]:
    html = fetch_html(LIST_URL)
    soup = BeautifulSoup(html, "html.parser")

    results: list[dict] = []
    for row in soup.select("table tbody tr"):
        cells = row.select("td")
        if len(cells) < 2:
            continue

        a = cells[0].select_one("a")
        if not a:
            continue
        name = a.get_text(strip=True)
        href = a.get("href", "")
        slug = slug_from_href(href) if href else name

        desc = (cells[1].select_one("span") or cells[1]).get_text(strip=True)

        skill_lv, slot_lv = _parse_name(name)
        skill = _extract_skill_from_desc(desc) or name

        results.append({
            "id": slug,
            "name": name,
            "slotLv": slot_lv,
            "skill": skill,
            "skillLv": skill_lv,
            "description": desc,
            "detailUrl": absolute_url(href) if href else "",
        })
    return results


if __name__ == "__main__":
    data = scrape()
    print(f"取得件数: {len(data)}")
    print_counter(data, "skill", "スキル別")
    print()
    print_sample_table(data, columns=["name", "skill", "skillLv", "slotLv"], n=10)