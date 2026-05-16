"""
共通ユーティリティ:
- URLヘルパー: BASE / LANG / list_url / absolute_url / slug_from_href
- fetch_html: URLからHTML取得（キャッシュ + レート制限付き）
- save_json: dict/listをJSONで保存
- 表示ヘルパー: print_sample_table / print_counter
"""
import hashlib
import json
import time
import unicodedata
from pathlib import Path
from typing import Any

import requests

# === パス ===
ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"
OUTPUT_DIR = ROOT / "output"
CACHE_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# === HTTP ===
USER_AGENT = "mh-wilds-simulator-bot/0.1 (contact: yuunagai0202@gmail.com)"
MIN_INTERVAL_SEC = 1.5

# === URL ===
BASE = "https://mhwilds.kiranico.com"
LANG = "ja"


def list_url(kind: str) -> str:
    return f"{BASE}/{LANG}/data/{kind}"


def absolute_url(href: str) -> str:
    if href.startswith("http"):
        return href
    if href.startswith("/"):
        return BASE + href
    return f"{BASE}/{href}"


def slug_from_href(href: str) -> str:
    return href.rstrip("/").rsplit("/", 1)[-1]


# === レート制限 + HTTP取得 ===
_last_request_at: float = 0.0


def _wait_rate_limit() -> None:
    global _last_request_at
    elapsed = time.time() - _last_request_at
    if elapsed < MIN_INTERVAL_SEC:
        time.sleep(MIN_INTERVAL_SEC - elapsed)
    _last_request_at = time.time()


def _cache_path(url: str) -> Path:
    h = hashlib.md5(url.encode()).hexdigest()
    return CACHE_DIR / f"{h}.html"


def fetch_html(url: str, force: bool = False) -> str:
    """URLからHTML取得。キャッシュあれば使う。force=True で再取得。"""
    cache_file = _cache_path(url)
    if cache_file.exists() and not force:
        return cache_file.read_text(encoding="utf-8")

    _wait_rate_limit()
    print(f"  GET {url}")
    res = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
    res.raise_for_status()
    html = res.text
    cache_file.write_text(html, encoding="utf-8")
    return html


# === 出力 ===
def save_json(filename: str, data: Any) -> None:
    path = OUTPUT_DIR / filename
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    n = len(data) if hasattr(data, "__len__") else "?"
    print(f"  saved {path} ({n} items)")


# === 表示ヘルパー（開発時の動作確認用）===
def _display_width(s: str) -> int:
    return sum(
        2 if unicodedata.east_asian_width(c) in ("W", "F") else 1
        for c in s
    )


def _pad_display(s: str, width: int) -> str:
    return s + " " * max(0, width - _display_width(s))


def _truncate_display(s: str, width: int) -> str:
    if _display_width(s) <= width:
        return s
    result, cur = "", 0
    for c in s:
        cw = 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1
        if cur + cw + 1 > width:
            return result + "…"
        result += c
        cur += cw
    return result + "…"


def print_sample_table(
    data: list[dict],
    columns: list[str],
    n: int = 5,
    max_col_width: int = 30,
) -> None:
    """データ先頭n件をテーブル表示"""
    if not data:
        print("(no data)")
        return
    sample = data[:n]
    widths: dict[str, int] = {}
    for col in columns:
        cands = [_display_width(col)]
        for row in sample:
            val = "" if row.get(col) is None else str(row.get(col))
            cands.append(min(_display_width(val), max_col_width))
        widths[col] = min(max(cands), max_col_width)

    header = " | ".join(_pad_display(col, widths[col]) for col in columns)
    print(header)
    print("-" * _display_width(header))
    for row in sample:
        cells = []
        for col in columns:
            val = "" if row.get(col) is None else str(row.get(col))
            val = _truncate_display(val, widths[col])
            cells.append(_pad_display(val, widths[col]))
        print(" | ".join(cells))


def print_counter(data: list[dict], key: str, label: str | None = None) -> None:
    """key列の値分布を表示"""
    from collections import Counter
    counts = Counter(d.get(key) for d in data)
    label = label or key
    print(f"\n[{label}] 分布 (ユニーク値: {len(counts)}):")
    for k, v in counts.most_common():
        print(f"  {k}: {v}")