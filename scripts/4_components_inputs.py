import json
import os
from pathlib import Path
import feedparser

Path("data").mkdir(exist_ok=True)

# 來源設定：可依需求增減 RSS
SOURCES = {
    "DRAM": {
        "source_name": "TrendForce / TechPowerUp",
        "feeds": ["https://www.techpowerup.com/rss/news"],
        "keywords": ["dram", "ddr5", "ddr4", "memory price", "sk hynix", "micron"],
    },
    "SSD": {
        "source_name": "TrendForce / TechPowerUp",
        "feeds": ["https://www.techpowerup.com/rss/news"],
        "keywords": ["ssd", "nand", "flash price", "nvme"],
    },
    "CPU": {
        "source_name": "Tom's Hardware / TechPowerUp",
        "feeds": [
            "https://www.tomshardware.com/feeds/all",
            "https://www.techpowerup.com/rss/news",
        ],
        "keywords": ["ryzen", "core ultra", "intel cpu", "amd cpu", "cpu price"],
    },
    "GPU": {
        "source_name": "Tom's Hardware / TechPowerUp",
        "feeds": [
            "https://www.tomshardware.com/feeds/all",
            "https://www.techpowerup.com/rss/news",
        ],
        "keywords": ["rtx 50", "rtx 40", "radeon", "gpu price", "graphics card price"],
    },
}

results = {}
for comp, cfg in SOURCES.items():
    hits = []
    for url in cfg["feeds"]:
        try:
            parsed = feedparser.parse(url)
            for entry in parsed.entries[:40]:
                title = entry.get("title", "")
                if any(k in title.lower() for k in cfg["keywords"]):
                    hits.append(f"{title} ({entry.get('link', '')})")
        except Exception as e:
            print(f"[WARN] {comp} RSS error: {e}")
    results[comp] = {
        "status": "n/a",
        "summary": "No recent pricing headlines found.",
        "source": cfg["source_name"],
        "headlines": hits[:5],
    }

api_key = os.environ.get("GEMINI_API_KEY")
if api_key:
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        payload = {k: v["headlines"] for k, v in results.items() if v["headlines"]}
        if payload:
            prompt = (
                "Analyze these PC component headlines and return ONLY valid JSON with keys "
                "for each component present (DRAM, SSD, CPU, GPU). Each value must be an object: "
                '{"status": "Up" | "Down" | "Stable" | "n/a", "summary": "<one short sentence under 18 words>"}.\n\n'
                f"Headlines:\n{json.dumps(payload, ensure_ascii=False)}"
            )
            resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
            raw_json = resp.text.strip().removeprefix("```json").removesuffix("```").strip()
            ai_data = json.loads(raw_json)
            for comp, info in ai_data.items():
                if comp in results:
                    results[comp]["status"] = info.get("status", "n/a")
                    results[comp]["summary"] = info.get("summary", results[comp]["summary"])
    except Exception as e:
        print(f"[WARN] Gemini component analysis failed: {e}")

Path("data/components.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print("[OK] Saved component trends to data/components.json")
