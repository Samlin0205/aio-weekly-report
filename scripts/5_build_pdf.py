import json
from datetime import datetime
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

# 優先嘗試載入系統安裝的思源黑體 (TTF/TTC)，找不到則退回 ReportLab 內建日文字型
CJK_FONT = "HeiseiKakuGo-W5"  # 內建日文黑體備援
font_candidates = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]
for fpath in font_candidates:
    if Path(fpath).exists():
        pdfmetrics.registerFont(TTFont("NotoCJK", fpath, subfontIndex=0))
        CJK_FONT = "NotoCJK"
        break
if CJK_FONT == "HeiseiKakuGo-W5":
    pdfmetrics.registerFont(UnicodeCIDFont(CJK_FONT))

Path("output").mkdir(exist_ok=True)
today = datetime.now().strftime("%Y-%m-%d")
pdf_path = Path(f"output/AIO_Weekly_Report_{today}__FULL.pdf")

config = json.loads(Path("config/settings.json").read_text(encoding="utf-8"))
macro = json.loads(Path("data/macro.json").read_text(encoding="utf-8")) if Path("data/macro.json").exists() else []
news = json.loads(Path("data/news.json").read_text(encoding="utf-8")) if Path("data/news.json").exists() else {"articles": [], "executive_summary": ""}
amazon = json.loads(Path("data/amazon.json").read_text(encoding="utf-8")) if Path("data/amazon.json").exists() else {}

doc = SimpleDocTemplate(str(pdf_path), pagesize=landscape(A4), rightMargin=28, leftMargin=28, topMargin=28, bottomMargin=28)
for style_name in ["Normal", "Title", "Heading2"]:
    styles[style_name].fontName = CJK_FONT
elements = []

# Page 1: Cover + Macro + Executive Summary
elements.append(Paragraph(f"<b>{config['report_title']}</b>", styles["Title"]))
elements.append(Paragraph(f"Weekly Edition | {today} | Prepared for: {config['prepared_for']}", styles["Normal"]))
elements.append(Spacer(1, 14))

elements.append(Paragraph("<b>1. Macro Economic — Raw Materials</b>", styles["Heading2"]))
macro_rows = [["Material", "Spot Price", "Unit", "1-Wk %", "6-Mo %", "12-Mo %", "Trend"]]
for m in macro:
    if "error" in m:
        macro_rows.append([m["name"], "n/a", "-", "-", "-", "-", "error"])
    else:
        macro_rows.append([m["name"], str(m["spot"]), m["unit"], f"{m['chg_1w']}%", f"{m['chg_6m']}%", f"{m['chg_12m']}%", m["trend"]])

t_macro = Table(macro_rows, colWidths=[110, 90, 90, 80, 80, 80, 80])
t_macro.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
    ("FONTSIZE", (0, 0), (-1, -1), 9),
]))
elements.append(t_macro)
elements.append(Spacer(1, 16))

elements.append(Paragraph("<b>2. Executive Summary (AI Generated)</b>", styles["Heading2"]))
for line in news.get("executive_summary", "").splitlines():
    if line.strip():
        elements.append(Paragraph(line.replace("**", ""), styles["Normal"]))
        elements.append(Spacer(1, 4))

# Page 2: News Headlines
elements.append(PageBreak())
elements.append(Paragraph(f"<b>Market News — Last {config['lookback_days']} Days ({len(news['articles'])} items)</b>", styles["Heading2"]))
news_rows = [["Date", "Region", "Source", "Brand", "Headline"]]
for a in news["articles"][:20]:
    news_rows.append([a["date"], a["region"], a["source"], a["brand"], a["title"][:95]])

t_news = Table(news_rows, colWidths=[70, 50, 100, 80, 460])
t_news.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
    ("FONTSIZE", (0, 0), (-1, -1), 8),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
]))
elements.append(t_news)

# Page 3: Amazon Best Sellers
for region, items in amazon.items():
    elements.append(PageBreak())
    elements.append(Paragraph(f"<b>Amazon Best Sellers — [{region}] Top 15</b>", styles["Heading2"]))
    amz_rows = [["#", "Product Name", "ASIN", "Price (USD)", "Change"]]
    if items:
        for r in items:
            price = f"${r['price_usd']}" if r.get("price_usd") is not None else "n/a"
            amz_rows.append([str(r["rank"]), r["name"], r["asin"], price, r["change"]])
    else:
        amz_rows.append(["-", "No data captured (blocked or DOM changed)", "-", "-", "-"])

    t_amz = Table(amz_rows, colWidths=[30, 430, 100, 90, 70])
    t_amz.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
    ]))
    elements.append(t_amz)

doc.build(elements)

# 自動掃描 output/ 裡所有 PDF，更新 reports.json 給 index.html 讀取
pdfs = sorted(Path("output").glob("AIO_Weekly_Report_*__FULL.pdf"), reverse=True)
manifest = []
for i, p in enumerate(pdfs):
    date_part = p.stem.replace("AIO_Weekly_Report_", "").replace("__FULL", "")
    manifest.append({
        "date": date_part,
        "label": f"{date_part} · latest report" if i == 0 else date_part,
        "file": f"./output/{p.name}",
        "latest": i == 0
    })

Path("output/reports.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"[OK] Built {pdf_path} and updated output/reports.json")
