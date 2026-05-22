#!/usr/bin/env python3
"""
物件自動検索スクリプト
健美家・楽待・アットホームで条件合致物件を探してDiscordに通知する
"""
import json
import logging
import os
import sys
import time
from pathlib import Path

# ローカル開発用: .env があれば読み込む（本番は環境変数で渡す）
_env_file = Path(__file__).parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

import config
from notifier import send_property, send_summary, send_error
from scrapers import KenbiyaScraper, RakumachiScraper, AtHomeScraper
from scrapers.base import Property

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("main")

SEEN_FILE = Path(__file__).parent / "seen_properties.json"


def load_seen() -> set[str]:
    if SEEN_FILE.exists():
        try:
            return set(json.loads(SEEN_FILE.read_text()))
        except Exception:
            return set()
    return set()


def save_seen(seen: set[str]) -> None:
    SEEN_FILE.write_text(json.dumps(sorted(seen), ensure_ascii=False, indent=2))


def is_valid_area(location: str) -> bool:
    if not location:
        return False
    if "大阪" in location:
        return True
    if "兵庫" in location:
        return any(city in location for city in config.HYOGO_SOUTH_CITIES)
    return False


def matches_criteria(prop: Property) -> bool:
    """全検索条件に合致するか判定"""
    if prop.yield_pct < config.MIN_YIELD_PCT:
        return False
    if prop.price_man > config.MAX_PRICE_MAN or prop.price_man <= 0:
        return False
    if prop.units is not None and prop.units < config.MIN_UNITS:
        return False
    if prop.structure and config.REQUIRED_STRUCTURE not in prop.structure:
        return False
    if prop.year_built is not None:
        if not (config.MIN_YEAR_BUILT <= prop.year_built <= config.MAX_YEAR_BUILT):
            return False
    if not is_valid_area(prop.location):
        return False
    return True


def run_scrapers() -> list[Property]:
    scrapers = [
        KenbiyaScraper(),
        RakumachiScraper(),
        AtHomeScraper(),
    ]
    all_props: list[Property] = []
    for scraper in scrapers:
        try:
            props = scraper.search()
            logger.info("[%s] 取得: %d件", scraper.SOURCE_NAME, len(props))
            all_props.extend(props)
        except Exception as e:
            logger.error("[%s] スクレイパーエラー: %s", scraper.SOURCE_NAME, e)
            if config.DISCORD_WEBHOOK_URL:
                send_error(config.DISCORD_WEBHOOK_URL, f"{scraper.SOURCE_NAME}: {e}")
    return all_props


def main() -> None:
    if not config.DISCORD_WEBHOOK_URL:
        logger.error("DISCORD_WEBHOOK_URL が設定されていません")
        sys.exit(1)

    seen = load_seen()
    logger.info("既存の確認済み物件: %d件", len(seen))

    all_props = run_scrapers()
    logger.info("全サイト合計取得: %d件", len(all_props))

    new_matched: list[Property] = []
    for prop in all_props:
        if prop.id in seen:
            continue
        seen.add(prop.id)
        if matches_criteria(prop):
            new_matched.append(prop)
            logger.info(
                "条件合致: [%s] %s | %.0f万円 | %.1f%% | %s | %s年築 | %s戸",
                prop.source, prop.title, prop.price_man, prop.yield_pct,
                prop.location, prop.year_built or "?", prop.units or "?",
            )

    # Discord 通知
    if new_matched:
        logger.info("Discord に %d件を通知します", len(new_matched))
        for prop in new_matched:
            send_property(config.DISCORD_WEBHOOK_URL, prop)
            time.sleep(0.5)  # Discord レートリミット対策
    else:
        logger.info("新着の条件合致物件なし")
        send_summary(config.DISCORD_WEBHOOK_URL, 0, len(all_props))

    save_seen(seen)
    logger.info("完了: 新着条件合致=%d件 / 全取得=%d件", len(new_matched), len(all_props))


if __name__ == "__main__":
    main()
