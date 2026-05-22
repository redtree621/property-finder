"""
健美家 (kenbiya.com) スクレイパー
対象: アパート 収益物件 — 大阪府・兵庫県
"""
import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import BaseScraper, Property

logger = logging.getLogger(__name__)

BASE = "https://www.kenbiya.com"

# 大阪・兵庫のアパート収益物件検索URL
# kenbiya は ?page=N でページネーション
SEARCH_URLS = [
    f"{BASE}/ar/ls/osaka/",
    f"{BASE}/ar/ls/hyogo/",
]


class KenbiyaScraper(BaseScraper):
    SOURCE_NAME = "kenbiya"
    MAX_PAGES = 3

    def search(self) -> list[Property]:
        results: list[Property] = []
        for base_url in SEARCH_URLS:
            for page in range(1, self.MAX_PAGES + 1):
                url = base_url if page == 1 else f"{base_url}?page={page}"
                props = self._parse_page(url)
                if not props:
                    break
                results.extend(props)
                logger.info("[kenbiya] %s page=%d → %d件", base_url, page, len(props))
        return results

    def _parse_page(self, url: str) -> list[Property]:
        resp = self.fetch(url)
        if not resp:
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        properties: list[Property] = []

        # 物件カードを探す — kenbiya はテーブル形式で表示
        # セレクタは実際のHTML確認後に調整が必要な場合あり
        rows = soup.select("table.list_table tr.list_tr") or \
               soup.select("div.dataList li") or \
               soup.select("ul.property-list li.property-item")

        if not rows:
            logger.warning("[kenbiya] セレクタにマッチする要素なし: %s", url)
            # フォールバック: リンクからプロパティIDを抽出して詳細ページを試みる
            rows = soup.select("a[href*='/ar/cl/']")
            if not rows:
                return []
            rows = list({a["href"]: a for a in rows}.values())  # dedup

        for row in rows:
            try:
                prop = self._parse_row(row)
                if prop:
                    properties.append(prop)
            except Exception as e:
                logger.debug("[kenbiya] 行パースエラー: %s", e)

        return properties

    def _parse_row(self, el) -> "Property | None":
        # 物件URL・ID
        link = el if el.name == "a" else el.find("a", href=re.compile(r"/ar/cl/"))
        if not link or not link.get("href"):
            return None

        href = link["href"]
        m = re.search(r"/ar/cl/(\d+)", href)
        if not m:
            return None
        prop_id = m.group(1)
        prop_url = urljoin(BASE, href)

        text_block = el.get_text(" ", strip=True)

        # タイトル
        title_el = el.select_one("h2, h3, .title, .name, .bukkenName") or link
        title = title_el.get_text(strip=True) if title_el else f"物件{prop_id}"

        # 価格
        price_el = el.select_one(".price, .kakaku, [class*='price'], [class*='kakaku']")
        price_text = price_el.get_text(strip=True) if price_el else ""
        price_man = self.parse_price(price_text) or self.parse_price(text_block)

        # 利回り
        yield_el = el.select_one(".rimawari, .yield, [class*='rimawari'], [class*='yield']")
        yield_text = yield_el.get_text(strip=True) if yield_el else ""
        yield_pct = self.parse_yield(yield_text) or self.parse_yield(text_block)

        # 所在地
        loc_el = el.select_one(".address, .location, [class*='address'], [class*='location']")
        location = loc_el.get_text(strip=True) if loc_el else ""

        # 構造・築年・戸数 (テキスト全体から抽出)
        structure = ""
        for kw in ["木造", "鉄骨", "RC", "SRC", "軽量鉄骨"]:
            if kw in text_block:
                structure = kw
                break

        year_built = self.parse_year(text_block)
        units = self.parse_units(text_block)

        # 画像
        img = el.select_one("img")
        image_url = urljoin(BASE, img["src"]) if img and img.get("src") else None

        if price_man is None and yield_pct is None:
            return None  # データが取れない行はスキップ

        return Property(
            id=self.make_id(prop_id),
            source=self.SOURCE_NAME,
            title=title,
            price_man=price_man or 0.0,
            yield_pct=yield_pct or 0.0,
            location=location,
            structure=structure,
            year_built=year_built,
            units=units,
            url=prop_url,
            image_url=image_url,
        )
