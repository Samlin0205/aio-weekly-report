import json
import re
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright

Path("data/history").mkdir(parents=True, exist_ok=True)
config = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))

# 各站點獨立語系與時區設定，降低 DE / JP 被擋機率
LOCALE_MAP = {
    "US": {"locale": "en-US", "tz": "America/New_York", "lang": "en-US,en;q=0.9"},
    "DE": {"locale": "de-DE", "tz": "Europe/Berlin", "lang": "de-DE,de;q=0.9,en;q=0.8"},
    "JP": {"locale": "ja-JP", "tz": "Asia/Tokyo", "lang": "ja-JP,ja;q=0.9,en;q=0.8"},
}

# 排除非一體式水冷主機的配件關鍵字
EXCLUDE_KEYWORDS = [
    "retention kit", "mounting kit", "mounting bracket", "bracket",
    "backplate", "standoff", "screw", "fitting", "coolant", "liquid",
    "thermal paste", "contact frame", "adapter", "cable", "controller",
    "リテンション", "ブラケット", "マウント", "グリス", "クーラント", "フィッティング",
    "halterung", "montagekit", "wärmeleitpaste", "kühlflüssigkeit", "anschluss"
]

# 注意：上面若單獨放 "liquid" 會誤殺 "liquid cooler"，改用更精準的詞
EXCLUDE_KEYWORDS = [
    "retention kit", "mounting kit", "mounting bracket", "bracket",
    "backplate", "standoff", "screw", "fitting", "coolant",
    "thermal paste", "contact frame", "adapter", "extension cable",
    "fan hub", "controller",
    "リテンション", "ブラケット", "マウントキット", "グリス", "クーラント", "フィッティング",
    "halterung", "montagekit", "wärmeleitpaste", "kühlflüssigkeit", "anschluss"
]


def is_accessory(name: str) -> bool:
    low = name.lower()
    return any(k in low for k in EXCLUDE_KEYWORDS)


def parse_price_usd(card, currency: str, rates: dict):
    price_text = ""
    for sel in [
        "span._cDEzb_p13n-sc-price_3mJ9Z",
        "span.p13n-sc-price",
        "span.a-price span.a-offscreen",
    ]:
        loc = card.locator(sel)
        if loc.count() > 0:
            price_text = loc.first.inner_text().strip()
            if price_text:
                break

    # 若專用元素沒抓到，退回從整張卡片尋找帶有貨幣符號的價格
    if not price_text:
        price_text = card.inner_text()

    clean_text = price_text.replace("\xa0", " ").strip()

    if currency == "EUR":
        # 嚴格比對德國站格式：例如 77,19 € 或 1.234,56 €
        m = re.search(r"(\d{1,3}(?:\.\d{3})*,\d{2})\s*€|€\s*(\d{1,3}(?:\.\d{3})*,\d{2})", clean_text)
        if not m:
            m = re.search(r"(\d{1,3}(?:\.\d{3})*,\d{2})", clean_text)
        if m:
            raw = (m.group(1) or (m.group(2) if m.lastindex and m.lastindex >= 2 else None))
            if raw:
                raw = raw.replace(".", "").replace(",", ".")
                try:
                    val = round(float(raw) * rates["EUR"], 2)
                    return val if 15 <= val <= 1000 else None
                except ValueError:
                    return None
        return None

    # US / JP 格式
    m = re.search(r"([\d,]+(?:\.\d{1,2})?)", clean_text)
    if not m:
        return None

    raw = m.group(1).replace(",", "")
    try:
        val = round(float(raw) * rates.get(currency, 1.0), 2)
        return val if 15 <= val <= 1000 else None
    except ValueError:
        return None

    raw = m.group(1).replace(",", "")
    try:
        val = round(float(raw) * rates.get(currency, 1.0), 2)
        # 簡單防呆：水冷散熱器價格若異常低於 15 美元，視為抓取異常回傳 None
        return val if val >= 15 else None
    except ValueError:
        return None

    raw = (m.group(1) or m.group(2)).strip()
    if currency == "JPY":
        raw = raw.replace(",", "").replace(".", "")
    else:
        raw = raw.replace(",", "")

    try:
        return round(float(raw) * rates.get(currency, 1.0), 2)
    except ValueError:
        return None


# 取得即時匯率換算 USD
rates = {"USD": 1.0, "EUR": 1.07, "JPY": 0.0065}
try:
    fx = requests.get("https://open.er-api.com/v6/latest/USD", timeout=10).json()["rates"]
    rates["EUR"] = 1.0 / fx.get("EUR", 0.93)
    rates["JPY"] = 1.0 / fx.get("JPY", 155.0)
except Exception as e:
    print(f"[WARN] FX fallback used: {e}")

prev_path = Path("data/history/amazon_prev.json")
prev_data = json.loads(prev_path.read_text(encoding="utf-8")) if prev_path.exists() else {}

current_data = {}

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--disable-blink-features=AutomationControlled"]
    )

    for site in config["amazon_bestsellers"]:
        region = site["region"]
        currency = site["currency"]
        loc_cfg = LOCALE_MAP.get(region, LOCALE_MAP["US"])
        prev_ranks = {r["asin"]: r["rank"] for r in prev_data.get(region, []) if r.get("asin")}
        items = []

        context = browser.new_context(
            locale=loc_cfg["locale"],
            timezone_id=loc_cfg["tz"],
            extra_http_headers={"Accept-Language": loc_cfg["lang"]},
            viewport={"width": 1366, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        # 最多嘗試 2 次，降低暫時性驗證頁失敗率
        for attempt in range(1, 3):
            try:
                page.goto(site["url"], wait_until="domcontentloaded", timeout=35000)
                page.wait_for_timeout(4000)
                # 稍微捲動觸發延遲載入的商品卡片
                page.evaluate("window.scrollTo(0, 1200)")
                page.wait_for_timeout(2000)

                cards = page.locator("#gridItemRoot").all()
                if not cards:
                    cards = page.locator("div.zg-grid-general-faceout").all()

                if not cards:
                    print(f"[WARN] Amazon {region} attempt {attempt}: 0 cards found (title: {page.title()})")
                    continue

                rank_counter = 0
                for card in cards[:30]:
                    if rank_counter >= 15:
                        break
                    text = card.inner_text()
                    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                    if not lines:
                        continue

                    href = card.locator("a").first.get_attribute("href") or ""
                    asin_match = re.search(r"/dp/([A-Z0-9]{10})", href)
                    asin = asin_match.group(1) if asin_match else ""

                    # 跳過第一行名次數字（如 #1）
                    name = lines[1] if (len(lines) > 1 and re.match(r"^#?\d+$", lines[0])) else lines[0]
                    name = name[:75]

                    # 排除扣具等配件
                    if is_accessory(name):
                        print(f"[SKIP] {region} accessory filtered: {name}")
                        continue

                    rank_counter += 1
                    price_usd = parse_price_usd(card, currency, rates)

                    if asin in prev_ranks:
                        diff = prev_ranks[asin] - rank_counter
                        change = f"+{diff}^" if diff > 0 else (f"{diff}v" if diff < 0 else "-")
                    else:
                        change = "NEW"

                    items.append({
                        "rank": rank_counter,
                        "name": name,
                        "asin": asin,
                        "price_usd": price_usd,
                        "change": change
                    })

                if items:
                    print(f"[OK] Amazon {region}: captured {len(items)} items (attempt {attempt})")
                    break

            except Exception as e:
                print(f"[WARN] Amazon {region} attempt {attempt} failed: {e}")

        context.close()
        current_data[region] = items

    browser.close()

# 若某地區這次被擋 (0 筆)，自動保留上一次成功的資料，避免 PDF 變空白
for region in list(current_data.keys()):
  if not current_data[region] and prev_data.get(region):
    print(
        f"[INFO] Amazon {region} empty this run, keeping previous cached data."
    )
    current_data[region] = prev_data[region]

Path("data/amazon.json").write_text(
    json.dumps(current_data, ensure_ascii=False, indent=2), encoding="utf-8"
)
if any(current_data.values()):
  prev_path.write_text(
      json.dumps(current_data, ensure_ascii=False, indent=2), encoding="utf-8"
  )
print("[OK] Saved Amazon rankings to data/amazon.json")

