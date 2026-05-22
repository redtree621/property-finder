import re
import time
import logging
from dataclasses import dataclass
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# 元号→西暦変換テーブル
ERA_MAP = {
    "令和": 2018,
    "平成": 1988,
    "昭和": 1925,
    "大正": 1911,
}


@dataclass
class Property:
    id: str            # "{source}:{property_id}"
    source: str        # kenbiya / rakumachi / athome
    title: str
    price_man: float   # 万円単位
    yield_pct: float   # %
    location: str
    structure: str     # 木造 等
    year_built: Optional[int]
    units: Optional[int]
    url: str
    image_url: Optional[str] = None


class BaseScraper:
    SOURCE_NAME = ""

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "ja-JP,ja;q=0.9,en-US;q=0.5,en;q=0.3",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }

    def search(self) -> list[Property]:
        raise NotImplementedError

    def fetch(self, url: str, params: dict = None, timeout: int = 20) -> Optional[requests.Response]:
        try:
            time.sleep(2)
            resp = requests.get(
                url, headers=self.HEADERS, params=params,
                timeout=timeout, allow_redirects=True
            )
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp
        except requests.RequestException as e:
            logger.error("[%s] fetch error %s: %s", self.SOURCE_NAME, url, e)
            return None

    def make_id(self, prop_id: str) -> str:
        return f"{self.SOURCE_NAME}:{prop_id}"

    # ===== 共通パースユーティリティ =====

    @staticmethod
    def parse_price(text: str) -> Optional[float]:
        """'2,500万円' / '2500万円' → 2500.0"""
        if not text:
            return None
        text = text.replace(",", "").replace(" ", "")
        m = re.search(r"([\d.]+)万円", text)
        if m:
            return float(m.group(1))
        m = re.search(r"([\d,]+)円", text.replace(",", ""))
        if m:
            return float(m.group(1)) / 10000
        return None

    @staticmethod
    def parse_yield(text: str) -> Optional[float]:
        """'12.5%' → 12.5"""
        if not text:
            return None
        m = re.search(r"([\d.]+)\s*%", text)
        return float(m.group(1)) if m else None

    @staticmethod
    def parse_year(text: str) -> Optional[int]:
        """'築1995年' / '平成7年' / '昭和55年建築' → 1995"""
        if not text:
            return None
        # 西暦
        m = re.search(r"(\d{4})\s*年", text)
        if m:
            y = int(m.group(1))
            if 1900 <= y <= 2030:
                return y
        # 元号
        for era, base in ERA_MAP.items():
            m = re.search(rf"{era}\s*(\d+)\s*年", text)
            if m:
                return base + int(m.group(1))
        # 築N年 → 現在年から逆算（概算）
        m = re.search(r"築\s*(\d+)\s*年", text)
        if m:
            from datetime import date
            return date.today().year - int(m.group(1))
        return None

    @staticmethod
    def parse_units(text: str) -> Optional[int]:
        """'8戸' / '全8室' → 8"""
        if not text:
            return None
        m = re.search(r"(\d+)\s*[戸室]", text)
        return int(m.group(1)) if m else None
