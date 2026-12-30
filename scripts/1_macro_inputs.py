import json
from pathlib import Path
import yfinance as yf

Path("data").mkdir(exist_ok=True)
config = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))

results = []
for item in config["macro_materials"]:
    symbol = item["symbol"]
    try:
        hist = yf.Ticker(symbol).history(period="1y")["Close"].dropna()
        spot = float(hist.iloc[-1])
        chg_1w = (spot / float(hist.iloc[-6]) - 1) * 100 if len(hist) >= 6 else 0.0
        chg_6m = (spot / float(hist.iloc[-126]) - 1) * 100 if len(hist) >= 126 else 0.0
        chg_12m = (spot / float(hist.iloc[0]) - 1) * 100 if len(hist) >= 2 else 0.0
        results.append({
            "name": item["name"],
            "unit": item["unit"],
            "spot": round(spot, 2),
            "chg_1w": round(chg_1w, 2),
            "chg_6m": round(chg_6m, 2),
            "chg_12m": round(chg_12m, 2),
            "trend": "Up" if chg_1w > 0 else "Down"
        })
    except Exception as e:
        results.append({"name": item["name"], "error": str(e)})

Path("data/macro.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"[OK] Saved {len(results)} macro materials to data/macro.json")
