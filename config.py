import os

# ===== 検索条件 =====
MIN_YIELD_PCT = 10.0      # 利回り10%以上
MAX_PRICE_MAN = 3000      # 3000万円以下
MIN_UNITS = 6             # 6戸以上
REQUIRED_STRUCTURE = "木造"
MIN_YEAR_BUILT = 1980
MAX_YEAR_BUILT = 2020

# 兵庫県南部の対象市区町村
HYOGO_SOUTH_CITIES = frozenset([
    "神戸市", "尼崎市", "西宮市", "芦屋市", "伊丹市",
    "宝塚市", "川西市", "明石市", "加古川市", "高砂市",
    "三木市", "小野市", "三田市", "淡路市", "稲美町",
    "播磨町",
])

DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")
