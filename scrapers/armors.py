"""防具をスクレイピング（シリーズ一覧 → シリーズ詳細の2段階）

- /ja/data/armor-series に「シリーズ一覧」テーブル
- 各シリーズ詳細は 4テーブル構成: ①説明 ②基本ステータス ③スロット+スキル ④要約
- 防具種別 = 頭/胴/腕/腰/脚防具
- 防具名で①②③をJOINして1防具オブジェクト構築
"""
import re
from bs4 import BeautifulSoup

from scrapers._common import (
    fetch_html, list_url, absolute_url, slug_from_href,
    print_counter, print_sample_table,
)

LIST_URL = list_url("armor-series")

PART_MAP = {
    "頭防具": "頭",
    "胴防具": "胴",
    "腕防具": "腕",
    "腰防具": "腰",
    "脚防具": "脚",
}

# `[3][1][0]` → [3, 1, 0]
SLOT_RE = re.compile(r"\[(\d)\]")

# 「<スキル名> +<Lv>」形式（スキル列のテキストパース用）
SKILL_TEXT_RE = re.compile(r"^(.+?)\s*\+(\d+)\s*$")


def _parse_slots(text: str) -> list[int]:
    """'[3][1][0]' → [3, 1, 0]、足りなければ0で埋める"""
    slots = [int(m) for m in SLOT_RE.findall(text)]
    while len(slots) < 3:
        slots.append(0)
    return slots[:3]


def _parse_skill_cell(cell) -> list[dict]:
    """スキル列から [{name, level, skillId}, ...] を抽出。
    DOMは `<a href="/ja/data/skills/<slug>">名前</a> <span>+Lv</span>` の繰り返し。
    """
    skills: list[dict] = []
    for a in cell.select("a[href*='/skills/']"):
        name = a.get_text(strip=True)
        slug = slug_from_href(a.get("href", ""))
        # +Lv は 直後の sibling テキスト or span
        lv_text = ""
        sib = a.next_sibling
        while sib and not lv_text:
            t = (sib.get_text(strip=True) if hasattr(sib, "get_text") else str(sib)).strip()
            if t:
                lv_text = t
                break
            sib = sib.next_sibling if sib else None
        m = re.search(r"\+?(\d+)", lv_text)
        level = int(m.group(1)) if m else 1
        skills.append({"name": name, "level": level, "skillId": slug})
    return skills


def _scrape_series_list() -> list[dict]:
    """シリーズ一覧ページから (id, name, detailUrl) を取得"""
    html = fetch_html(LIST_URL)
    soup = BeautifulSoup(html, "html.parser")

    series_list: list[dict] = []
    for row in soup.select("table tbody tr"):
        cells = row.select("td")
        if len(cells) < 6:
            continue
        a = cells[0].select_one("a")
        if not a:
            continue
        name = (a.select_one("span") or a).get_text(strip=True)
        href = a.get("href", "")
        slug = slug_from_href(href) if href else name
        series_list.append({
            "id": slug,
            "name": name,
            "detailUrl": absolute_url(href) if href else "",
        })
    return series_list


def _table_rows(t):
    """<tbody>がない素のtable向けに、行を取得（最初がヘッダーならスキップ）"""
    rows = t.select("tbody tr")
    if rows:
        return rows
    rows = t.select("tr")
    if rows:
        head_text = rows[0].get_text()
        if any(k in head_text for k in ("防御力", "火耐性", "スロット", "装備スキル")):
            return rows[1:]
    return rows


def _parse_series_detail(series: dict) -> list[dict]:
    """シリーズ詳細ページから 5部位の防具データを返す。

    戦略: ②ステータステーブルと③スロット+スキルテーブルを「防具名」でJOIN。
    Kiranicoは <thead> を使わずに普通の <tr> でヘッダーを書いてるので、
    テーブル全体のテキストで識別 + _table_rows でヘッダー行をスキップする。
    """
    html = fetch_html(series["detailUrl"])
    soup = BeautifulSoup(html, "html.parser")

    tables = soup.select("table")
    if len(tables) < 3:
        return []

    # テーブル全体テキストで識別（theadがないので）
    stats_table = None
    slot_table = None
    for t in tables:
        txt = t.get_text()
        if stats_table is None and "防御力" in txt and "火耐性" in txt:
            stats_table = t
        elif slot_table is None and "スロット" in txt and "装備スキル" in txt:
            slot_table = t

    if not stats_table or not slot_table:
        return []

    # ②をパース → name -> {part, defense, resistances}
    by_name: dict[str, dict] = {}
    for row in _table_rows(stats_table):
        cells = row.select("td")
        if len(cells) < 8:
            continue
        part_raw = cells[0].get_text(strip=True)
        part = PART_MAP.get(part_raw, part_raw)
        name = cells[1].get_text(strip=True)
        try:
            defense = int(cells[2].get_text(strip=True) or 0)
            res = {
                "fire": int(cells[3].get_text(strip=True) or 0),
                "water": int(cells[4].get_text(strip=True) or 0),
                "thunder": int(cells[5].get_text(strip=True) or 0),
                "ice": int(cells[6].get_text(strip=True) or 0),
                "dragon": int(cells[7].get_text(strip=True) or 0),
            }
        except ValueError:
            continue
        by_name[name] = {
            "part": part,
            "defense": defense,
            "resistances": res,
        }

    # ③をパース → name の slots/skills を埋める
    # スキル無しシリーズはセル数3の場合あり → スキル列は任意扱い
    for row in _table_rows(slot_table):
        cells = row.select("td")
        if len(cells) < 3:
            continue
        name = cells[1].get_text(strip=True)
        if name not in by_name:
            continue
        by_name[name]["slots"] = _parse_slots(cells[2].get_text(strip=True))
        by_name[name]["skills"] = _parse_skill_cell(cells[3]) if len(cells) >= 4 else []

    # 出力配列に整形
    armors: list[dict] = []
    for name, info in by_name.items():
        armors.append({
            "id": f"{series['id']}-{info['part']}",
            "name": name,
            "part": info["part"],
            "seriesId": series["id"],
            "seriesName": series["name"],
            "defense": info["defense"],
            "resistances": info["resistances"],
            "slots": info.get("slots", [0, 0, 0]),
            "skills": info.get("skills", []),
        })
    return armors


def scrape() -> list[dict]:
    series_list = _scrape_series_list()
    print(f"  シリーズ数: {len(series_list)}")

    all_armors: list[dict] = []
    for i, series in enumerate(series_list, 1):
        if i % 20 == 0:
            print(f"  {i}/{len(series_list)}")
        all_armors.extend(_parse_series_detail(series))
    return all_armors


if __name__ == "__main__":
    data = scrape()
    print(f"取得件数: {len(data)}")
    print_counter(data, "part", "部位別")
    print()
    print_sample_table(
        data,
        columns=["name", "part", "seriesName", "defense", "slots"],
        n=10,
    )