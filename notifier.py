"""Discord Webhook 通知"""
import logging
import time
from datetime import datetime

import requests

from scrapers.base import Property

logger = logging.getLogger(__name__)

SOURCE_LABELS = {
    "kenbiya": "健美家",
    "rakumachi": "楽待",
    "athome": "アットホーム",
}

SOURCE_COLORS = {
    "kenbiya": 0xE8522D,
    "rakumachi": 0x2E86C1,
    "athome": 0x27AE60,
}


def _yield_color(yield_pct: float) -> int:
    if yield_pct >= 15:
        return 0x00CC44  # 高利回り → 緑
    if yield_pct >= 12:
        return 0xFFCC00  # 中利回り → 黄
    return 0xFF8800      # 基準以上 → オレンジ


def send_property(webhook_url: str, prop: Property) -> bool:
    source_label = SOURCE_LABELS.get(prop.source, prop.source)
    year_label = f"{prop.year_built}年築" if prop.year_built else "築年不明"
    units_label = f"{prop.units}戸" if prop.units else "戸数不明"

    fields = [
        {"name": "💰 価格", "value": f"**{prop.price_man:,.0f}万円**", "inline": True},
        {"name": "📈 利回り", "value": f"**{prop.yield_pct:.1f}%**", "inline": True},
        {"name": "📍 所在地", "value": prop.location or "不明", "inline": False},
        {"name": "🏠 構造", "value": prop.structure or "不明", "inline": True},
        {"name": "📅 築年", "value": year_label, "inline": True},
        {"name": "🚪 戸数", "value": units_label, "inline": True},
    ]

    embed = {
        "title": f"🏢 {prop.title}",
        "url": prop.url,
        "color": _yield_color(prop.yield_pct),
        "fields": fields,
        "footer": {
            "text": f"{source_label} • {datetime.now().strftime('%Y-%m-%d %H:%M JST')}"
        },
    }
    if prop.image_url:
        embed["thumbnail"] = {"url": prop.image_url}

    payload = {
        "username": "物件ウォッチャー",
        "embeds": [embed],
    }

    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        resp.raise_for_status()
        return True
    except requests.RequestException as e:
        logger.error("Discord通知失敗: %s", e)
        return False


def send_summary(webhook_url: str, found: int, total_searched: int) -> None:
    """検索結果のサマリー通知（新着0件の場合のみ）"""
    payload = {
        "username": "物件ウォッチャー",
        "content": (
            f"🔍 検索完了 — {total_searched}件を確認、新着条件合致物件: **{found}件**\n"
            f"検索時刻: {datetime.now().strftime('%Y-%m-%d %H:%M JST')}"
        ),
    }
    try:
        requests.post(webhook_url, json=payload, timeout=10)
    except requests.RequestException as e:
        logger.error("Discord サマリー通知失敗: %s", e)


def send_error(webhook_url: str, message: str) -> None:
    payload = {
        "username": "物件ウォッチャー",
        "content": f"⚠️ エラーが発生しました: {message}",
    }
    try:
        requests.post(webhook_url, json=payload, timeout=10)
    except requests.RequestException:
        pass
