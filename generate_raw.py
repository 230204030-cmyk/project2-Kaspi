"""Generate data_raw.csv: simulated Kaspi Magazin seller orders, Jan-Jun 2026.

REAL base (taken from public sources, see data_note.pdf):
  * Seller delivery tariffs from 1 Jan 2026 (ex-VAT): guide.kaspi.kz/partner/ru/shop/delivery/shipping/q2288
  * Three commission levels 12.5% / 7.3% / 15.5% (incl. VAT) per category: konabayev.com/ru/blog/kaspi-commission-2026
  * Orders > 150 mln in 2025, delivery subsidy ~85 bln (2025) -> ~100 bln (2026): digitalbusiness.kz, finratings.kz
SIMULATED (assumptions, NOT real Kaspi data): order values, cost of goods, category->commission mapping,
  seller list, delivery-type mix, and all the "dirt" (formats, duplicates, missing values, impossible numbers).
Seed is fixed, so everyone running this script gets the same file.
"""
import numpy as np
import pandas as pd

SEED = 42
N_ORDERS = 3000
rng = np.random.default_rng(SEED)

# category -> (commission % incl. VAT [assumed mapping to the 3 real levels], mean cost-of-goods share of price [assumed])
CATS = {
    "Electronics accessories": (12.5, 0.78),
    "Home & kitchen":          (12.5, 0.74),
    "Clothing":                (15.5, 0.70),
    "Beauty":                  (15.5, 0.68),
    "Kids":                    (12.5, 0.72),
    "Groceries & household":   (7.3,  0.84),
}
cat_names = list(CATS)

def tariff(value, dtype):
    """Real Kaspi seller delivery fee from 1 Jan 2026, ex-VAT, KZT (orders up to 5 kg)."""
    if value < 1000:  return 49
    if value < 3000:  return 149
    if value < 5000:  return 199
    if value < 10000: return 699 if dtype == "City" else 799
    return {"City": 1099, "Kazakhstan": 1299, "Express": 1699}[dtype]

# --- 60 anonymous sellers, each in one category, each with its own cost level
sellers = pd.DataFrame({
    "seller_id": [f"S{i:03d}" for i in range(1, 61)],
    "category": rng.choice(cat_names, 60, p=[.2, .2, .2, .15, .1, .15]),
})
sellers["cogs_share"] = [np.clip(CATS[c][1] + rng.normal(0, 0.04), 0.5, 0.92) for c in sellers.category]
sellers["weight"] = rng.lognormal(0, 0.8, 60)

idx = rng.choice(60, N_ORDERS, p=sellers.weight / sellers.weight.sum())
o = sellers.iloc[idx].reset_index(drop=True)
o["order_id"] = [f"K26-{i:05d}" for i in range(1, N_ORDERS + 1)]
days = rng.integers(0, 181, N_ORDERS)
o["order_date"] = pd.Timestamp("2026-01-01") + pd.to_timedelta(days, unit="D")
o["order_value"] = np.clip(np.round(rng.lognormal(np.log(6500), 0.9, N_ORDERS), -1), 200, 80000)
o["delivery_type"] = rng.choice(["City", "Kazakhstan", "Express"], N_ORDERS, p=[.55, .25, .20])
o["weight_kg"] = np.round(np.clip(rng.lognormal(-0.2, 0.7, N_ORDERS), 0.05, 5.0), 2)
o["delivery_fee"] = [tariff(v, d) for v, d in zip(o.order_value, o.delivery_type)]
o["cogs"] = np.round(o.order_value * np.clip(o.cogs_share + rng.normal(0, 0.03, N_ORDERS), 0.4, 0.97))
o["commission_pct"] = [CATS[c][0] for c in o.category]
clean = o[["order_id", "order_date", "seller_id", "category", "order_value", "weight_kg",
           "delivery_type", "delivery_fee", "cogs", "commission_pct"]].copy()

# ------------------------------------------------------------------ add dirt
raw = clean.astype(object).copy()

def pick(options, p=None):
    return options[rng.choice(len(options), p=p)]

# dates in mixed formats
def fmt_date(d):
    k = rng.integers(0, 3)
    return [d.strftime("%Y-%m-%d"), d.strftime("%d.%m.%Y"), d.strftime("%d %b %Y")][k]
raw["order_date"] = [fmt_date(d) for d in clean.order_date]

# category: Russian / English / case / spaces
RU = {"Electronics accessories": "Аксессуары для электроники", "Home & kitchen": "Дом и кухня",
      "Clothing": "Одежда", "Beauty": "Красота", "Kids": "Детские товары",
      "Groceries & household": "Продукты и бытовая химия"}
def dirty_cat(c):
    r = rng.random()
    if r < .25: return RU[c]
    if r < .35: return c.lower()
    if r < .45: return " " + c + " "
    if r < .50: return c.upper()
    return c
raw["category"] = [dirty_cat(c) for c in clean.category]

# delivery type variants
DT = {"City": ["City", "city", "Город", "по городу"], "Kazakhstan": ["Kazakhstan", "KZ", "По Казахстану", "kazakhstan"],
      "Express": ["Express", "express", "Экспресс"]}
raw["delivery_type"] = [DT[d][rng.integers(0, len(DT[d]))] for d in clean.delivery_type]

# money formats
def dirty_money(v):
    r = rng.random()
    v = float(v)
    if r < .15: return f"{int(v):,}".replace(",", " ")
    if r < .25: return f"{int(v)} ₸"
    if r < .30: return f"{v:.1f}"
    if r < .33: return f"{v/1000:.2f} тыс"          # thousands -> unit trap
    return str(int(v))
raw["order_value"] = [dirty_money(v) for v in clean.order_value]
raw["delivery_fee"] = [dirty_money(v) if rng.random() < .3 else str(int(v)) for v in clean.delivery_fee]
raw["cogs"] = [str(int(v)) for v in clean.cogs]
raw["commission_pct"] = [str(v).replace(".", ",") if rng.random() < .1 else str(v) for v in clean.commission_pct]

# missing values with different codes
def holes(col, share, codes):
    m = rng.random(len(raw)) < share
    raw.loc[m, col] = [codes[rng.integers(0, len(codes))] for _ in range(m.sum())]
holes("cogs", .025, ["", "N/A", "-999"])
holes("weight_kg", .04, ["", "n/a", "-999"])
holes("seller_id", .01, [""])
holes("delivery_type", .01, [""])

# impossible values
bad = rng.choice(len(raw), 12, replace=False)
raw.loc[bad[:4], "order_value"] = "0"
raw.loc[bad[4:7], "order_value"] = "-5400"
raw.loc[bad[7:9], "order_value"] = "9999999"
raw.loc[bad[9:11], "weight_kg"] = "500"
raw.loc[bad[11], "weight_kg"] = "0"
typo = rng.choice(len(raw), 15, replace=False)      # wrong delivery fee typed in
raw.loc[typo, "delivery_fee"] = [str(rng.choice([4, 99, 7990, 19900])) for _ in typo]

# exact duplicates (~3%)
dups = raw.sample(int(0.03 * len(raw)), random_state=SEED)
raw = pd.concat([raw, dups]).sample(frac=1, random_state=SEED).reset_index(drop=True)

raw.to_csv("data_raw.csv", index=False, encoding="utf-8")
print("raw rows:", len(raw), "| columns:", raw.shape[1])
