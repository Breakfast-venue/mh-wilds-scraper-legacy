"""武器一覧をスクレイピング（Playwright版・id抽出）

- /ja/data/weapons は Radix UI の Tabs（[role='tab']）× 14 で JS切替
- 各タブ id="radix-...-trigger-XXX" から武器種コード XXX を抽出
- WEAPON_TYPE_NAMES でコード→日本語名マッピング
"""
import re
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from scrapers._common import (
    list_url, absolute_url, slug_from_href,
    print_counter, print_sample_table, USER_AGENT,
)

LIST_URL = list_url("weapons")

# 武器種コード → 日本語名（実行結果みて未マップを埋める）
WEAPON_TYPE_NAMES = {
    "LONG_SWORD": "大剣",
    "SHORT_SWORD": "片手剣",
    "TWIN_SWORD": "双剣",
    "TACHI": "太刀",
    "HAMMER": "ハンマー",
    "WHISTLE": "狩猟笛",
    "LANCE": "ランス",
    "GUN_LANCE": "ガンランス",
    "SLASH_AXE": "スラッシュアックス",
    "CHARGE_AXE": "チャージアックス",
    "ROD": "操虫棍",  # Kiranicoの内部命名はINSECT_GLAIVEではなくROD
    "BOW": "弓",
    "LIGHT_BOWGUN": "ライトボウガン",
    "HEAVY_BOWGUN": "ヘビィボウガン",
}

# id="radix-:R...:-trigger-LONG_SWORD" から末尾の LONG_SWORD を抽出
TRIGGER_ID_RE = re.compile(r"-trigger-(.+)$")
SLOT_TO_LV = {"①": 1, "②": 2, "③": 3, "ー": 0, "-": 0, "—": 0, "−": 0}


def _parse_slots(text: str) -> list[int]:
    slots = [SLOT_TO_LV.get(c, 0) for c in text if c in SLOT_TO_LV]
    while len(slots) < 3:
        slots.append(0)
    return slots[:3]


def _parse_skill_cell(cell) -> list[dict]:
    skills = []
    for a in cell.select("a[href*='/skills/']"):
        name = a.get_text(strip=True)
        slug = slug_from_href(a.get("href", ""))
        lv_text = ""
        sib = a.next_sibling
        while sib:
            t = (sib.get_text(strip=True) if hasattr(sib, "get_text") else str(sib)).strip()
            if t:
                lv_text = t
                break
            sib = sib.next_sibling
        m = re.search(r"\+?(\d+)", lv_text)
        level = int(m.group(1)) if m else 1
        skills.append({"name": name, "level": level, "skillId": slug})
    return skills


def _parse_html_for_weapons(html: str, weapon_type: str, type_code: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select("table tbody tr")
    out = []
    for row in rows:
        cells = row.select("td")
        if len(cells) < 4:
            continue
        a = row.select_one("a[href*='/weapons/']")
        if not a:
            continue
        name = (a.select_one("span") or a).get_text(strip=True)
        slug = slug_from_href(a.get("href", ""))
        weapon = {
            "id": slug,
            "type": weapon_type,
            "typeCode": type_code,
            "name": name,
            "atk": 0,
            "affinity": 0,
            "slots": [0, 0, 0],
            "skills": [],
            "detailUrl": absolute_url(a.get("href", "")),
        }

        # スロット
        for cell in cells:
            t = cell.get_text(strip=True)
            if any(c in t for c in SLOT_TO_LV):
                weapon["slots"] = _parse_slots(t)
                break

        # スキル
        for cell in cells:
            if cell.select("a[href*='/skills/']"):
                weapon["skills"] = _parse_skill_cell(cell)
                break

        # ボウガン装填弾
        if type_code in ("LIGHT_BOWGUN", "HEAVY_BOWGUN"):
            for cell in cells:
                smalls = cell.select("small")
                if smalls and any("弾" in s.get_text() for s in smalls):
                    weapon["ammo"] = [
                        s.get_text(strip=True) for s in smalls if s.get_text(strip=True)
                    ]
                    break

        # 数値系（攻撃力・会心・防御ボーナス）
        for cell in cells:
            t = cell.get_text(strip=True)
            if any(c in t for c in SLOT_TO_LV):
                continue
            if cell.select("a, img, svg, small"):
                continue
            m_def = re.search(r"\+(\d+)\s*Def", t)
            if m_def:
                weapon["defenseBonus"] = int(m_def.group(1))
                continue
            m_pct = re.search(r"([+\-]?\d+)%", t)
            if m_pct:
                weapon["affinity"] = int(m_pct.group(1))
                continue
            if t.isdigit() and weapon["atk"] == 0:
                weapon["atk"] = int(t)

        out.append(weapon)
    return out


def _extract_type_code(tab_id: str) -> str:
    m = TRIGGER_ID_RE.search(tab_id or "")
    return m.group(1) if m else "UNKNOWN"


def scrape() -> list[dict]:
    all_weapons = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(user_agent=USER_AGENT)
        page = ctx.new_page()
        page.goto(LIST_URL, wait_until="networkidle")
        page.wait_for_selector("[role='tab']")

        # 全タブのidを先にdump（マッピング検証用）
        tab_ids = page.locator("[role='tab']").evaluate_all(
            "els => els.map(el => el.id)"
        )
        print(f"  タブ数: {len(tab_ids)}")
        print("  全武器種コード:")
        for i, tid in enumerate(tab_ids):
            code = _extract_type_code(tid)
            jp = WEAPON_TYPE_NAMES.get(code, "❓未マップ")
            print(f"    [{i:2}] {code:25} → {jp}")
        print()

        for idx in range(len(tab_ids)):
            code = _extract_type_code(tab_ids[idx])
            wt = WEAPON_TYPE_NAMES.get(code, code)
            print(f"  [{idx}] {code} ({wt}) を取得中...")
            try:
                page.locator("[role='tab']").nth(idx).click(timeout=5000)
            except Exception as e:
                print(f"    クリック失敗: {e}")
                continue
            page.wait_for_timeout(800)
            html = page.content()
            weapons = _parse_html_for_weapons(html, wt, code)
            if weapons:
                print(f"    取得: {len(weapons)}件 (先頭: {weapons[0]['name']})")
            else:
                print(f"    取得: 0件")
            all_weapons.extend(weapons)
        browser.close()
    return all_weapons


if __name__ == "__main__":
    data = scrape()
    print(f"\n合計: {len(data)}件")
    print_counter(data, "type", "武器種別")
    print()
    print_sample_table(
        data,
        columns=["name", "type", "atk", "affinity", "slots"],
        n=20,
    )