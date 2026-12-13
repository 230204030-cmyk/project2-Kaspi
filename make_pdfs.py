import json
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle

R = json.load(open("results.json"))
p1, p2 = R["pair1"], R["pair2"]
ss = getSampleStyleSheet()
H = ParagraphStyle("H", parent=ss["Title"], fontSize=15, leading=18, spaceAfter=4, alignment=0)
B = ParagraphStyle("B", parent=ss["Normal"], fontSize=9.2, leading=12)
S = ParagraphStyle("S", parent=B, fontSize=7.6, leading=9.6, textColor=colors.HexColor("#444444"))
def fmt_p(p): return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"

# ------------------------------------------------------------------ memo
doc = SimpleDocTemplate("memo.pdf", pagesize=A4, leftMargin=16*mm, rightMargin=16*mm, topMargin=13*mm, bottomMargin=12*mm)
rows = [
 ("Problem", "Since 1 January 2026 Kaspi Magazin charges sellers a new delivery fee. It depends on the order value, the weight and the delivery type. "
             "Kaspi says it still pays part of the delivery itself (about 85 bln tenge in 2025, about 100 bln planned for 2026), "
             "but the press wrote that delivery gets more expensive for sellers. For a seller this means less profit on every order."),
 ("Bottleneck", "The delivery fee taken at handover. At 5,000 tenge it jumps from 199 to 699-799 tenge, so orders of 5,000-9,999 tenge "
                f"pay the most: {R['by_band'][3]['delivery']:.1f}% of the order value on average, against {R['by_band'][2]['delivery']:.1f}% for orders of 3,000-4,999."),
 ("H1 (pair 1)", "Net margin per order is lower for orders of 5,000-9,999 tenge than for orders of 3,000-4,999 tenge."),
 ("H0 (pair 1)", "The average net margin is the same in both groups. Tested with a Welch t-test at the 5% level."),
 ("H1 / H0 (pair 2)", "H1: the share of orders that lose money is different for 5,000-9,999 and for 10,000+ tenge orders. "
                      "H0: the share is the same. Tested with chi-square at the 5% level."),
 ("Result", f"Pair 1: H0 rejected. Margin is {p1['mean_5_10k']}% against {p1['mean_3_5k']}%, a gap of {abs(p1['diff_pp'])} points "
            f"(95% CI {p1['ci95'][0]} to {p1['ci95'][1]}, {fmt_p(p1['p'])}, n = {p1['n_5_10k']} and {p1['n_3_5k']}). "
            f"Pair 2: H0 rejected. {p2['loss_share_5_10k']}% of orders lose money in the 5-10k group and {p2['loss_share_10k']}% in the 10k+ group "
            f"(chi-square = {p2['chi2']}, {fmt_p(p2['p'])})."),
 ("Advice", "Sellers should check every product priced at 5,000-9,999 tenge. Options: sell it in a bundle so the order reaches 10,000+, raise the price, or cut the cost. "
            "Start with categories that have the 7.3% commission, they have the least room. Kaspi could make the step at 5,000 tenge smoother. "
            "The next thing I would test is Kazakhstan and Express delivery."),
]
data = [[Paragraph(f"<b>{a}</b>", B), Paragraph(b, B)] for a, b in rows]
t = Table(data, colWidths=[27*mm, 150*mm])
t.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "TOP"), ("LINEBELOW", (0,0), (-1,-1), 0.3, colors.lightgrey),
                       ("TOPPADDING", (0,0), (-1,-1), 3), ("BOTTOMPADDING", (0,0), (-1,-1), 3)]))
story = [Paragraph("Kaspi sellers: delivery tariff squeeze on mid-priced orders", H),
         Paragraph("Project 2, Task 2 | Data Analytics | simulated orders Jan-Jun 2026 built on the real 2026 Kaspi tariff table", S),
         Spacer(1, 4), t, Spacer(1, 4),
         Image("chart_margin_by_order_size.png", width=118*mm, height=44*mm),
         Paragraph("<b>Important.</b> The orders are simulated (seed 42). The tariff table is real. Order values, cost of goods and which category gets which commission are my own assumptions. "
                   "So this shows what the real tariff does to a realistic seller, not what real Kaspi sellers earn. "
                   "I also have no 2025 baseline, because I could not find the old tariff in an official source. I compare order sizes, not years.", S),
         Spacer(1, 3),
         Paragraph("Public evidence: (1) Kaspi Guide, seller delivery tariffs from 1 Jan 2026, guide.kaspi.kz/partner/ru/shop/delivery/shipping/q2288; "
                   "(2) Digital Business, 15 Dec 2025, digitalbusiness.kz/2025-12-15/kaspi-magazin-menyaet-tarifi-dostavki-dlya-prodavtsov/; "
                   "(3) Finratings.kz, finratings.kz/news/9941-kaspi-dostavka-stanet-dorozhe-kogo-zatronut-novye-tarify-s-2026-goda/. All read 13 Dec 2026.", S)]
doc.build(story)

# ------------------------------------------------------------------ data note
doc = SimpleDocTemplate("data_note.pdf", pagesize=A4, leftMargin=16*mm, rightMargin=16*mm, topMargin=13*mm, bottomMargin=12*mm)
def sec(h, txt): return [Paragraph(f"<b>{h}</b>", B), Paragraph(txt, B), Spacer(1, 4)]
story = [Paragraph("Data note: Kaspi seller orders (simulated), Jan-Jun 2026", H)]
story += sec("What is in the files",
    f"data_raw.csv has {R['raw_rows']} rows and 10 columns, exactly as generated, with mistakes in it. data_clean.csv has {R['clean_rows']} rows and 17 columns. "
    "One row is one order from one of 60 anonymous sellers in 6 categories. Every column is described in data_dictionary.csv. "
    "The cleaning steps and how many rows each step touched are in cleaning_log.txt and analysis.ipynb. Run generate_raw.py and then analysis.py and you get the same files.")
story += sec("What is real (all pages read on 13 Dec 2026)",
    "1) Seller delivery tariffs from 1 Jan 2026, without VAT: guide.kaspi.kz/partner/ru/shop/delivery/shipping/q2288 (page updated 16 Jun 2026). "
    "I used them as written: 49 / 149 / 199 tenge for orders up to 1,000 / 3,000 / 5,000; 699 (city) or 799 (Kazakhstan, Express) for 5,000-9,999; "
    "1,099 / 1,299 / 1,699 (city / Kazakhstan / Express) for 10,000+ and up to 5 kg. "
    "2) Background: more than 150 mln orders delivered in 2025, delivery subsidy about 85 bln tenge in 2025 and about 100 bln planned for 2026 "
    "(digitalbusiness.kz/2025-12-15/kaspi-magazin-menyaet-tarifi-dostavki-dlya-prodavtsov/ and finratings.kz/news/9941-kaspi-dostavka-stanet-dorozhe-kogo-zatronut-novye-tarify-s-2026-goda/). "
    "3) Commission levels 12.5%, 7.3% and 15.5% with VAT, taken from a blog that reads Kaspi's 2026 table (konabayev.com/ru/blog/kaspi-commission-2026/). This is a second-hand source. "
    "4) Item price allowed from 10 to 5,000,000 tenge (same blog, quoting Kaspi Guide). I used it as the rule for impossible values.")
story += sec("What I made up",
    "Random seed 42. Order value follows a lognormal distribution with a median of 6,500 tenge, rounded to 10 and limited to 200-80,000. "
    "Delivery type: City 55%, Kazakhstan 25%, Express 20%. Weight: lognormal, limited to 0.05-5 kg. "
    "Cost of goods is 68-84% of the price depending on the category, with some random noise per seller and per order. "
    "Which category gets which commission is my guess (Electronics accessories, Home and kitchen, Kids: 12.5%; Clothing, Beauty: 15.5%; Groceries: 7.3%). "
    "I added the mess on purpose: 3% duplicate rows, three date formats, Russian and English names, prices written with spaces, the tenge sign or in thousands, "
    "missing values (empty, N/A, -999), impossible values (0, negative, 9,999,999, weight 0 or 500 kg) and wrong delivery fees.")
story += sec("Bias check",
    "What is missing: real sellers, returns and cancellations, VAT effects, discounts and promotions, parcels over 5 kg. "
    "Period: January to June 2026 only, so I cannot say how much profit changed compared with 2025. "
    "How this can push the result: profit is built from the real tariff plus my own cost assumptions, so part of the squeeze at 5,000-9,999 tenge is built in from the start. "
    "If real sellers have higher margins the effect would be smaller, if lower, bigger. The size of the gap says nothing about real sellers.")
story += sec("Do not use it for",
    "Estimating real Kaspi seller profits, judging a real seller or category, or setting prices. There is no personal data: no names, phones, IIN or addresses. Seller and order IDs are invented.")
doc.build(story)
