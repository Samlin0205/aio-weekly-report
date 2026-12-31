import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import feedparser
import time  # 若檔案最上方還沒有這行，請補上

Path("data").mkdir(exist_ok=True)
config = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
brands = config["brands_monitored"]
keywords = ["aio", "liquid cooler", "water cooling", "wasserkühlung", "簡易水冷"] + [b.lower() for b in brands]

cutoff = datetime.now(timezone.utc) - timedelta(days=config.get("lookback_days", 7))
articles = []

for feed in config["rss_feeds"]:
    try:
        parsed = feedparser.parse(feed["url"])
        for entry in parsed.entries:
            title = entry.get("title", "")
            summary = entry.get("summary", "")
            text = f"{title} {summary}".lower()
            if not any(k in text for k in keywords):
                continue

            matched_brand = next((b for b in brands if b.lower() in text), "General")
            published_parsed = entry.get("published_parsed")
            if published_parsed:
                pub_dt = datetime(*published_parsed[:6], tzinfo=timezone.utc)
                if pub_dt < cutoff:
                    continue
                pub_str = pub_dt.strftime("%Y-%m-%d")
            else:
                pub_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

            articles.append({
                "date": pub_str,
                "region": feed["region"],
                "source": feed["name"],
                "brand": matched_brand,
                "title": title,
                "link": entry.get("link", "")
            })
    except Exception as e:
        print(f"[WARN] RSS failed ({feed['name']}): {e}")

# 呼叫 Gemini API 產生摘要
ai_summary = "No GEMINI_API_KEY configured. Showing raw collected headlines."
api_key = os.environ.get("GEMINI_API_KEY")
if api_key and articles:
  from google import genai

  client = genai.Client(api_key=api_key)
  headlines_text = "\n".join([
      f"- [{a['date']}] ({a['brand']} / {a['source']}) {a['title']}"
      for a in articles[:30]
  ])
  prompt = (
      "You are a senior PC cooling hardware PM. Summarize these AIO liquid"
      " cooling news headlines into 4 concise executive bullet points in"
      " English (cover brand activity, new launches, pricing, and highlight any"
      " be quiet! / Asetek mentions):\n\n"
      + headlines_text
  )

  ai_summary = "Gemini summary failed after retries."
  # 先嘗試輕量版 (較不易 503)，失敗會等幾秒再試，最多 3 次
  for attempt in range(1, 4):
    model_name = "gemini-3.5-flash-lite" if attempt <= 2 else "gemini-3.5-flash"
    try:
      resp = client.models.generate_content(model=model_name, contents=prompt)
      ai_summary = resp.text.strip()
      print(f"[OK] Gemini summary generated using {model_name}")
      break
    except Exception as e:
      print(f"[WARN] {model_name} attempt {attempt} failed: {e}")
      ai_summary = f"Gemini summary failed: {e}"
      if attempt < 3:
        time.sleep(5 * attempt)

output = {"articles": articles[:40], "executive_summary": ai_summary}
Path("data/news.json").write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"[OK] Saved {len(output['articles'])} articles to data/news.json")
