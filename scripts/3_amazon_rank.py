import json
import re
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright

Path("data/history").mkdir(parents=True, exist_ok=True)
config = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))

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
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
    )
    page = context.new_page()

    for site in config["amazon_bestsellers"]:
        region = site["region"]
        currency = site["currency"]
        items = []
        try:
            page.goto(site["url"], wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)
            cards = page.locator("#gridItemRoot").all()[:15]
            prev_ranks = {r["asin"]: r["rank"] for r in prev_data.get(region, []) if r.get("asin")}

            for idx, card in enumerate(cards, start=1):
                text = card.inner_text()
                lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                href = card.locator("a").first.get_attribute("href") or ""
                asin_match = re.search(r"/dp/([A-Z0-9]{10})", href)
                asin = asin_match.group(1) if asin_match else ""
                name = lines[1][:70] if len(lines) > 1 else (lines[0][:70] if lines else "N/A")

                price_match = re.search(r"[\$€¥£]\s?([\d.,]+)", text)
                price_usd = None
                if price_match:
                    raw = price_match.group(1).replace(",", "")
                    if currency == "EUR" and "." in raw and "," not in price_match.group(1):
                        pass
                    try:
                        price_usd = round(float(raw) * rates[currency], 2)
                    except ValueError:
                        price_usd = None

                if asin in prev_ranks:
                    diff = prev_ranks[asin] - idx
                    change = f"+{diff}^" if diff > 0 else (f"{diff}v" if diff < 0 else "-")
                else:
                    change = "NEW"

                items.append({
                    "rank": idx,
                    "name": name,
                    "asin": asin,
                    "price_usd": price_usd,
                    "change": change
                })
        except Exception as e:
            print(f"[WARN] Amazon {region} scrape failed: {e}")

        current_data[region] = items
    browser.close()

Path("data/amazon.json").write_text(json.dumps(current_data, ensure_ascii=False, indent=2), encoding="utf-8")
if any(current_data.values()):
    prev_path.write_text(json.dumps(current_data, ensure_ascii=False, indent=2), encoding="utf-8")
print("[OK] Saved Amazon rankings to data/amazon.json")
