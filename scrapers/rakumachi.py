"""
楽待 (rakumachi.jp) スクレイパー
対象: アパート 収益物件 — 大阪府・兵庫県
"""
import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .base import BaseScraper, Property

logger = logging.getLogger(__name__)

BASE = "https://www.rakumachi.jp"

# 楽待 URL:
# /syuuekibukken/area/{pref}/ で検索
# クエリ: ?page=N  (1始まり)
# 種別コード: ?type[]= 1=アパート, 2=マンション, 3=戸建, 4=土地, 6=店舗, 7=事務所
SEARCH_URLS = [
    f"{BASE}/syuuekibukken/area/osaka/?type[]=1",    # 大阪アパート
    f"{BASE}/syuuekibukken/area/hyogo/?type[]=1",    # 兵庫アパート
]


class RakumachiScraper(BaseScraper):
    SOURCE_NAME = "rakumachi"
    MAX_PAGES = 3

    def search(self) -> list[Property]:
        results: list[Property] = []
        for base_url in SEARCH_URLS:
            for page in range(1, self.MAX_PAGES + 1):
                sep = "&" if "?" in base_url else "?"
                url = base_url if page == 1 else f"{base_url}{sep}page={page}"
                props = self._parse_page(url)
                if not props:
                    break
                results.extend(props)
                logger.info("[rakumachi] %s page=%d → %d件", base_url, page, len(props))
        return results

    def _parse_page(self, url: str) -> list[Property]:
        resp = self.fetch(url)
        if not resp:
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        properties: list[Property] = []

        # 楽待の物件一覧セレクタ
        items = (
            soup.select("ul.object-list li.object-list__item") or
            soup.select("div.bukken-list div.bukken-item") or
            soup.select("li[class*='property']") or
            soup.select("div[class*='bukken']")
        )

        if not items:
            # フォールバック: 物件詳細URLのリンクから収集
            links = soup.select("a[href*='/syuuekibukken/bukken/']")
            items = list({a["href"]: a for a in links}.values())
            if not items:
                logger.warning("[rakumachi] セレクタにマッチする要素なし: %s", url)
                return []

        for item in items:
            try:
                prop = self._parse_item(item)
                if prop:
                    properties.append(prop)
            except Exception as e:
                logger.debug("[rakumachi] 行パースエラー: %s", e)

        return properties

    def _parse_item(self, el) -> "Property | None":
        # URL・ID
        link = el if el.name == "a" else el.find("a", href=re.compile(r"/syuuekibukken/bukken/"))
        if not link or not link.get("href"):
            return None

        href = link["href"]
        m = re.search(r"/syuuekibukken/bukken/(\d+)", href)
        if not m:
            return None
        prop_id = m.group(1)
        prop_url = urljoin(BASE, href)

        text_block = el.get_text(" ", strip=True)

        # タイトル
        title_el = (
            el.select_one(".object-list__name, .bukken-name, h2, h3, .title") or link
        )
        title = title_el.get_text(strip=True) if title_el else f"物件{prop_id}"

        # 価格
        price_el = el.select_one(
            ".object-list__price, .price, [class*='kakaku'], [class*='price']"
        )
        price_text = price_el.get_text(strip=True) if price_el else ""
        price_man = self.parse_price(price_text) or self.parse_price(text_block)

        # 利回り
        yield_el = el.select_one(
            ".object-list__rimawari, .rimawari, [class*='rimawari'], [class*='yield']"
        )
        yield_text = yield_el.get_text(strip=True) if yield_el else ""
        yield_pct = self.parse_yield(yield_text) or self.parse_yield(text_block)

        # 所在地
        loc_el = el.select_one(
            ".object-list__location, .location, .address, [class*='address']"
        )
        location = loc_el.get_text(strip=True) if loc_el else ""

        # 構造
        structure = ""
        for kw in ["木造", "鉄骨", "RC", "SRC", "軽量鉄骨"]:
            if kw in text_block:
                structure = kw
                break

        year_built = self.parse_year(text_block)
        units = self.parse_units(text_block)

        img = el.select_one("img")
        image_url = urljoin(BASE, img["src"]) if img and img.get("src") else None

        if price_man is None and yield_pct is None:
            return None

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
