import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# 註冊 ReportLab 內建日文/漢字字型，避免 JP 商品名稱變成方塊
CJK_FONT = "HeiseiKakuGo-W5"
pdfmetrics.registerFont(UnicodeCIDFont(CJK_FONT))

Path("output").mkdir(exist_ok=True)

# 讀取各階段產出的 JSON 資料
macro_path = Path("data/macro.json")
news_path = Path("data/news.json")
amazon_path = Path("data/amazon.json")
comp_path = Path("data/components.json")

macro_data = json.loads(macro_path.read_text(encoding="utf-8")) if macro_path.exists() else []
news_data = json.loads(news_path.read_text(encoding="utf-8")) if news_path.exists() else {"articles": [], "executive_summary": "No summary available."}
amazon_data = json.loads(amazon_path.read_text(encoding="utf-8")) if amazon_path.exists() else {}
comp_data = json.loads(comp_path.read_text(encoding="utf-8")) if comp_path.exists() else {}

today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
pdf_filename = f"AIO_Weekly_Report_{today_str}__FULL.pdf"
pdf_path = Path("output") / pdf_filename

# 配色設定（對齊你的範例圖商務藍風格）
NAVY = colors.HexColor("#1B3B8A")
LIGHT_BG = colors.HexColor("#F2F5FC")
BORDER_GRAY = colors.HexColor("#D5DCE6")
TEXT_DARK = colors.HexColor("#1F2937")
TEXT_MUTED = colors.HexColor("#5B6577")
COLOR_UP = colors.HexColor("#C0392B")     # 紅字（上漲／成本壓力）
COLOR_DOWN = colors.HexColor("#1E8449")   # 綠字（下跌／成本緩解）

styles = getSampleStyleSheet()
for s_name in ["Normal", "Title", "Heading2"]:
    styles[s_name].fontName = CJK_FONT

title_style = ParagraphStyle(
    "CoverTitle",
    parent=styles["Normal"],
    fontName=CJK_FONT,
    fontSize=20,
    leading=25,
    textColor=NAVY,
    alignment=1,  # 置中
    spaceAfter=4,
)
subtitle_style = ParagraphStyle(
    "CoverSubtitle",
    parent=styles["Normal"],
    fontName=CJK_FONT,
    fontSize=9.5,
    leading=13,
    textColor=TEXT_DARK,
    alignment=1,
    spaceAfter=2,
)
prep_style = ParagraphStyle(
    "CoverPrep",
    parent=styles["Normal"],
    fontName=CJK_FONT,
    fontSize=8,
    leading=11,
    textColor=TEXT_MUTED,
    alignment=1,
    spaceAfter=10,
)
card_header_style = ParagraphStyle(
    "CardHeader",
    parent=styles["Normal"],
    fontName=CJK_FONT,
    fontSize=9.5,
    leading=12,
    textColor=colors.white,
)
cell_style = ParagraphStyle(
    "CellText",
    parent=styles["Normal"],
    fontName=CJK_FONT,
    fontSize=8,
    leading=11,
    textColor=TEXT_DARK,
)
cell_small = ParagraphStyle(
    "CellSmall",
    parent=styles["Normal"],
    fontName=CJK_FONT,
    fontSize=7,
    leading=9.5,
    textColor=TEXT_MUTED,
)
section_heading = ParagraphStyle(
    "SecHeading",
    parent=styles["Normal"],
    fontName=CJK_FONT,
    fontSize=12,
    leading=16,
    textColor=NAVY,
    spaceBefore=8,
    spaceAfter=6,
)
body_style = ParagraphStyle(
    "BodyTextCJK",
    parent=styles["Normal"],
    fontName=CJK_FONT,
    fontSize=8.5,
    leading=13,
    textColor=TEXT_DARK,
)


def fmt_pct(val, label):
    if val is None or val == "n/a":
        return f"<font color='#5B6577'>n/a {label}</font>"
    try:
        num = float(val)
        color = "#C0392B" if num > 0 else ("#1E8449" if num < 0 else "#5B6577")
        sign = "+" if num > 0 else ""
        return f"<font color='{color}'>{sign}{num:.2f}% {label}</font>"
    except (TypeError, ValueError):
        return f"<font color='#5B6577'>{val} {label}</font>"


def trend_badge(trend):
    t = str(trend or "n/a").strip()
    tl = t.lower()
    if tl == "up":
        return "<font color='#C0392B'><b>▲ Up</b></font>"
    if tl == "down":
        return "<font color='#1E8449'><b>▼ Down</b></font>"
    if tl == "stable":
        return "<font color='#1F2937'><b>— Stable</b></font>"
    return f"<font color='#5B6577'>{t}</font>"


def build_macro_panel():
    rows = [[Paragraph("<b>MACRO ECONOMIC · Raw Materials Cost</b>", card_header_style), ""]]
    for m in macro_data:
        if "error" in m:
            continue
        name = m.get("name", "Material")
        spot = m.get("spot", "n/a")
        unit = m.get("unit", "")
        chg_1w = fmt_pct(m.get("chg_1w"), "1-wk")
        chg_6m = fmt_pct(m.get("chg_6m"), "6-mo")
        chg_12m = fmt_pct(m.get("chg_12m"), "12-mo")

        left_html = (
            f"<b><font size='9.5'>{name}</font></b><br/>"
            f"<font size='7.5' color='#1F2937'>Spot: {spot} {unit}</font><br/>"
            f"<font size='6.8'>{chg_1w} · {chg_6m} · {chg_12m}</font>"
        )
        right_html = trend_badge(m.get("trend"))
        rows.append([Paragraph(left_html, cell_style), Paragraph(right_html, cell_style)])

    # 來源註記列
    rows.append([
        Paragraph(
            "<font size='6.5' color='#5B6577'>Source: Yahoo Finance Futures (Copper: HG=F, Aluminum: ALI=F, Brent Crude: BZ=F)</font>",
            cell_small,
        ),
        "",
    ])

    # Takeaway 區塊
    up_list = [m["name"] for m in macro_data if str(m.get("trend", "")).lower() == "up"]
    down_list = [m["name"] for m in macro_data if str(m.get("trend", "")).lower() == "down"]
    if up_list and down_list:
        takeaway_txt = f"Mixed: {', '.join(up_list)} up; {', '.join(down_list)} down — net AIO BOM pressure modest."
    elif up_list:
        takeaway_txt = f"Rising: {', '.join(up_list)} trending up — monitor short-term cold plate / freight cost."
    elif down_list:
        takeaway_txt = f"Easing: {', '.join(down_list)} trending down — favorable for short-term AIO BOM cost."
    else:
        takeaway_txt = "No major raw material shocks detected this week."

    rows.append([
        Paragraph(
            f"<font color='#1B3B8A' size='8'><b>TAKEAWAY</b></font><br/>"
            f"<font size='7.5'>{takeaway_txt}</font>",
            cell_style,
        ),
        "",
    ])

    tbl = Table(rows, colWidths=[66 * mm, 22 * mm])
    tbl.setStyle(TableStyle([
        ("SPAN", (0, 0), (1, 0)),
        ("SPAN", (0, -2), (1, -2)),
        ("SPAN", (0, -1), (1, -1)),
        ("BACKGROUND", (0, 0), (1, 0), NAVY),
        ("BACKGROUND", (0, 1), (1, -2), colors.white),
        ("BACKGROUND", (0, -1), (1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
        ("LINEBELOW", (0, 1), (-1, -3), 0.4, BORDER_GRAY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (1, -3), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
    ]))
    return tbl


def build_components_panel():
    rows = [[Paragraph("<b>KEY COMPONENTS · CPU / GPU / DRAM / SSD</b>", card_header_style), ""]]
    order = ["CPU", "GPU", "DRAM", "SSD"]
    for comp in order:
        info = comp_data.get(comp, {})
        status = info.get("status", "n/a")
        summary = info.get("summary", "No recent pricing headlines found.")
        source = info.get("source", "TechPowerUp / Tom's Hardware")

        left_html = (
            f"<b><font size='9.5'>{comp}</font></b><br/>"
            f"<font size='7' color='#5B6577'>{summary}</font><br/>"
            f"<font size='6.2' color='#7B8596'>Source: {source}</font>"
        )
        right_html = trend_badge(status)
        rows.append([Paragraph(left_html, cell_style), Paragraph(right_html, cell_style)])

    # Takeaway 區塊
    active_ups = [k for k in order if str(comp_data.get(k, {}).get("status", "")).lower() == "up"]
    if active_ups:
        comp_takeaway = f"Watch {', '.join(active_ups)} pricing signals; potential spillover on DIY build budgets."
    else:
        comp_takeaway = "No major cost shocks in the component complex this week. AIO demand remains in line with CPU refresh cycles."

    rows.append([
        Paragraph(
            f"<font color='#1B3B8A' size='8'><b>TAKEAWAY</b></font><br/>"
            f"<font size='7.5'>{comp_takeaway}</font>",
            cell_style,
        ),
        "",
    ])

    tbl = Table(rows, colWidths=[66 * mm, 22 * mm])
    tbl.setStyle(TableStyle([
        ("SPAN", (0, 0), (1, 0)),
        ("SPAN", (0, -1), (1, -1)),
        ("BACKGROUND", (0, 0), (1, 0), NAVY),
        ("BACKGROUND", (0, 1), (1, -2), colors.white),
        ("BACKGROUND", (0, -1), (1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
        ("LINEBELOW", (0, 1), (-1, -2), 0.4, BORDER_GRAY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 1), (1, -2), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
        ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
    ]))
    return tbl


doc = SimpleDocTemplate(
    str(pdf_path),
    pagesize=A4,
    leftMargin=14 * mm,
    rightMargin=14 * mm,
    topMargin=14 * mm,
    bottomMargin=14 * mm,
)

story = []

# ==========================================
# 第 1 頁：雙欄商務封面頁（Macro + Components）
# ==========================================
story.append(Spacer(1, 10 * mm))
story.append(Paragraph("AIO Liquid Cooling<br/>Market Intelligence Report", title_style))
story.append(HRFlowable(width="100%", thickness=1.5, color=NAVY, spaceBefore=6, spaceAfter=8))
story.append(Paragraph(f"Weekly Edition  |  {today_str}", subtitle_style))
story.append(Paragraph("Prepared for: Sam Lin / Be quiet! ", prep_style))
story.append(Spacer(1, 6 * mm))

dual_col = Table(
    [[build_macro_panel(), "", build_components_panel()]],
    colWidths=[88 * mm, 6 * mm, 88 * mm],
)
dual_col.setStyle(TableStyle([
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ("TOPPADDING", (0, 0), (-1, -1), 0),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
]))
story.append(dual_col)
story.append(Spacer(1, 10 * mm))
story.append(Paragraph(
    "<font color='#1B3B8A' size='8.5'><b>Part 1  Market News &amp; Executive Summary</b></font>"
    "   ·   "
    "<font color='#1B3B8A' size='8.5'><b>Part 2  Amazon Best Sellers Rankings (US / DE / JP)</b></font>",
    ParagraphStyle("FooterNav", parent=styles["Normal"], fontName=CJK_FONT, alignment=1),
))
story.append(PageBreak())

# ==========================================
# 第 2 頁：Executive Summary & Market News
# ==========================================
story.append(Paragraph("1. Executive Summary (AI Generated)", section_heading))
exec_summary = news_data.get("executive_summary", "").replace("\n", "<br/>")
summary_box = Table([[Paragraph(exec_summary, body_style)]], colWidths=[182 * mm])
summary_box.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
    ("BOX", (0, 0), (-1, -1), 0.6, BORDER_GRAY),
    ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ("TOPPADDING", (0, 0), (-1, -1), 8),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
]))
story.append(summary_box)
story.append(Spacer(1, 6 * mm))

articles = news_data.get("articles", [])
story.append(Paragraph(f"2. Market News — Last 7 Days ({len(articles)} items)", section_heading))

news_rows = [["Date", "Region", "Source", "Brand", "Headline"]]
for a in articles[:25]:
    news_rows.append([
        a.get("date", ""),
        a.get("region", ""),
        a.get("source", "")[:16],
        a.get("brand", "General")[:14],
        Paragraph(a.get("title", "")[:110], ParagraphStyle("NewsHead", parent=cell_small, textColor=TEXT_DARK)),
    ])

if len(news_rows) == 1:
    news_rows.append(["-", "-", "-", "-", "No AIO liquid cooling headlines collected in the past 7 days."])

t_news = Table(news_rows, colWidths=[20 * mm, 14 * mm, 26 * mm, 22 * mm, 100 * mm], repeatRows=1)
t_news.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
    ("FONTSIZE", (0, 0), (-1, -1), 7),
    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("TOPPADDING", (0, 0), (-1, -1), 4),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
]))
story.append(t_news)

# ==========================================
# 第 3～5 頁：Amazon Best Sellers (US / DE / JP)
# ==========================================
for region in ["US", "DE", "JP"]:
    story.append(PageBreak())
    story.append(Paragraph(f"Amazon Best Sellers — [{region}] Top 15", section_heading))
    items = amazon_data.get(region, [])
    amz_rows = [["#", "Product Name", "ASIN", "Price (USD)", "Change"]]
    if not items:
        amz_rows.append(["-", "No data captured (blocked or DOM changed)", "-", "-", "-"])
    else:
        for r in items:
            price_str = f"${r['price_usd']}" if r.get("price_usd") is not None else "n/a"
            amz_rows.append([
                str(r.get("rank", "")),
                r.get("name", "")[:70],
                r.get("asin", ""),
                price_str,
                r.get("change", "NEW"),
            ])

    t_amz = Table(amz_rows, colWidths=[10 * mm, 106 * mm, 26 * mm, 22 * mm, 18 * mm], repeatRows=1)
    t_amz.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, -1), CJK_FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t_amz)

doc.build(story)

# 同步更新 output/reports.json 供 GitHub Pages 歷期清單讀取
pdfs = sorted(Path("output").glob("*.pdf"), key=lambda p: p.name, reverse=True)
reports_index = []
for p in pdfs:
    parts = p.name.split("_")
    date_part = next((pt for pt in parts if len(pt) == 10 and pt.count("-") == 2), today_str)
    reports_index.append({
        "date": date_part,
        "filename": p.name,
        "url": f"output/{p.name}",
    })

# 同步更新 output/reports.json 供 GitHub Pages 歷期清單讀取
pdfs = sorted(Path("output").glob("*.pdf"), key=lambda p: p.name, reverse=True)
reports_index = []
for i, p in enumerate(pdfs):
    parts = p.name.split("_")
    date_part = next((pt for pt in parts if len(pt) == 10 and pt.count("-") == 2), today_str)
    reports_index.append({
        "date": date_part,
        "filename": p.name,
        "file": p.name,
        "url": f"output/{p.name}",
        "latest": i == 0,
    })

Path("output/reports.json").write_text(
    json.dumps(reports_index, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"[OK] Built {pdf_path} and updated output/reports.json")
(
    json.dumps(reports_index, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"[OK] Built {pdf_path} and updated output/reports.json")
 ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"[OK] Built {pdf_path} and updated output/reports.json")
