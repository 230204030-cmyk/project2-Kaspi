# %% [markdown]
# # Kaspi sellers: delivery tariff squeeze (Jan-Jun 2026)
# Cleaning `data_raw.csv` -> `data_clean.csv`, then two hypothesis tests.
# Run `generate_raw.py` first (or use the `data_raw.csv` already in the repo). Same input -> same output.

# %%
import json, re
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

log = []
def note(msg):
    log.append(msg); print(msg)

raw = pd.read_csv("data_raw.csv", dtype=str, keep_default_na=False)
note(f"Raw rows: {len(raw)}")
df = raw.copy()

# %% [markdown]
# ## Step 1. Exact duplicates

# %%
n = len(df); df = df.drop_duplicates().reset_index(drop=True)
note(f"1. Exact duplicate rows removed: {n - len(df)} (kept first copy)")

# %% [markdown]
# ## Step 2. Text columns: category, delivery type, seller

# %%
CAT = {"аксессуары для электроники": "Electronics accessories", "electronics accessories": "Electronics accessories",
       "дом и кухня": "Home & kitchen", "home & kitchen": "Home & kitchen",
       "одежда": "Clothing", "clothing": "Clothing",
       "красота": "Beauty", "beauty": "Beauty",
       "детские товары": "Kids", "kids": "Kids",
       "продукты и бытовая химия": "Groceries & household", "groceries & household": "Groceries & household"}
df["category"] = df["category"].str.strip().str.lower().map(CAT)
note(f"2a. Category variants (RU/EN/case/spaces) mapped to 6 names; unmapped: {df.category.isna().sum()}")

DT = {"city": "City", "город": "City", "по городу": "City",
      "kazakhstan": "Kazakhstan", "kz": "Kazakhstan", "по казахстану": "Kazakhstan",
      "express": "Express", "экспресс": "Express"}
df["delivery_type"] = df["delivery_type"].str.strip().str.lower().map(DT)
n = len(df); df = df.dropna(subset=["delivery_type"]).reset_index(drop=True)
note(f"2b. Rows without delivery type dropped: {n - len(df)} (the tariff depends on it, cannot be guessed)")
df["seller_id"] = df["seller_id"].replace("", np.nan)
note(f"2c. Missing seller_id kept as empty: {df.seller_id.isna().sum()} (seller is not used in the tests)")

# %% [markdown]
# ## Step 3. Dates and numbers (one unit system: tenge, no VAT)

# %%
def parse_date(s):
    for f in ("%Y-%m-%d", "%d.%m.%Y", "%d %b %Y"):
        try: return pd.to_datetime(s, format=f)
        except ValueError: pass
    return pd.NaT
df["order_date"] = df["order_date"].map(parse_date)
note(f"3a. Dates parsed from 3 formats; unparsed: {df.order_date.isna().sum()}")

MISSING = {"", "n/a", "na", "-999"}
def parse_num(s):
    s = str(s).strip().lower()
    if s in MISSING: return np.nan
    mult = 1000 if ("тыс" in s or s.endswith("k")) else 1
    s = re.sub(r"[^\d.,\-]", "", s.replace("\u00a0", "")).replace(",", ".")
    return float(s) * mult if s not in ("", "-", ".") else np.nan
for c in ["order_value", "weight_kg", "delivery_fee", "cogs", "commission_pct"]:
    df[c] = df[c].map(parse_num)
note("3b. Numbers parsed: spaces, the tenge sign, decimal commas and 'тыс' (thousands) unified to plain tenge")

# %% [markdown]
# ## Step 4. Impossible values and missing values

# %%
# Kaspi allows item prices from 10 to 5,000,000 tenge (guide.kaspi.kz, Магазин: seller rules)
n = len(df); df = df[(df.order_value >= 10) & (df.order_value <= 5_000_000)].reset_index(drop=True)
note(f"4a. Orders with value <=0 or > 5 mln tenge removed: {n - len(df)} (outside Kaspi's allowed price range)")
n = len(df); df = df[df.order_value <= 80_000].reset_index(drop=True)
note(f"4b. Orders above 80,000 tenge removed: {n - len(df)} (none expected; the model covers up to 80k)")
bad_w = (df.weight_kg <= 0) | (df.weight_kg > 5)
df.loc[bad_w, "weight_kg"] = np.nan
note(f"4c. Impossible weights (0 or >5 kg; tariff table covers up to 5 kg) set to missing: {int(bad_w.sum())}. "
     f"Missing weights kept ({int(df.weight_kg.isna().sum())}); weight is not used in the tests")
n = len(df); df = df.dropna(subset=["cogs"]).reset_index(drop=True)
note(f"4d. Rows with missing cost of goods dropped: {n - len(df)} (needed to compute profit; imputing it would invent the target)")

# %% [markdown]
# ## Step 5. Delivery fee: rebuild from the official 2026 tariff

# %%
def tariff(value, dtype):
    if value < 1000:  return 49
    if value < 3000:  return 149
    if value < 5000:  return 199
    if value < 10000: return 699 if dtype == "City" else 799
    return {"City": 1099, "Kazakhstan": 1299, "Express": 1699}[dtype]
official = [tariff(v, d) for v, d in zip(df.order_value, df.delivery_type)]
wrong = (df.delivery_fee != official)
note(f"5. Delivery fee differs from the official tariff in {int(wrong.sum())} rows (typing errors / unit errors): replaced by the tariff value")
df["delivery_fee"] = official

# %% [markdown]
# ## Step 6. Derived columns

# %%
df["order_band"] = pd.cut(df.order_value, [0, 1000, 3000, 5000, 10000, np.inf], right=False,
                          labels=["<1k", "1-3k", "3-5k", "5-10k", "10k+"])
df["commission_kzt"] = (df.order_value * df.commission_pct / 100).round(0)
df["net_profit_kzt"] = df.order_value - df.cogs - df.commission_kzt - df.delivery_fee
df["delivery_share_pct"] = (df.delivery_fee / df.order_value * 100).round(2)
df["net_margin_pct"] = (df.net_profit_kzt / df.order_value * 100).round(2)
df["loss_flag"] = (df.net_profit_kzt <= 0).astype(int)
df["month"] = df.order_date.dt.month

q1, q3 = df.net_margin_pct.quantile([.25, .75]); iqr = q3 - q1
out = ((df.net_margin_pct < q1 - 3 * iqr) | (df.net_margin_pct > q3 + 3 * iqr)).sum()
note(f"6. Outlier check on net margin %: {int(out)} points beyond 3xIQR; kept (low-value orders can have very negative margin by design of the tariff)")
df = df.drop_duplicates(subset="order_id").reset_index(drop=True)
note(f"Clean rows: {len(df)}, columns: {df.shape[1]}")

cols = ["order_id", "order_date", "month", "seller_id", "category", "commission_pct", "order_value", "order_band",
        "weight_kg", "delivery_type", "delivery_fee", "cogs", "commission_kzt", "net_profit_kzt",
        "delivery_share_pct", "net_margin_pct", "loss_flag"]
df[cols].to_csv("data_clean.csv", index=False)

# %% [markdown]
# ## Hypothesis pair 1 (t-test, Welch)
# **H0:** mean net margin per order (%) is the same for orders of 3,000-4,999 tenge and 5,000-9,999 tenge.
# **H1:** it is lower for orders of 5,000-9,999 tenge (the tariff jumps from 199 to 699-799 tenge at 5,000).

# %%
a = df.loc[df.order_band == "3-5k", "net_margin_pct"]
b = df.loc[df.order_band == "5-10k", "net_margin_pct"]
t, p1 = stats.ttest_ind(b, a, equal_var=False, alternative="less")
diff = b.mean() - a.mean()
se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
ci = (diff - 1.96 * se, diff + 1.96 * se)
r1 = dict(n_3_5k=len(a), n_5_10k=len(b), mean_3_5k=round(a.mean(), 2), mean_5_10k=round(b.mean(), 2),
          diff_pp=round(diff, 2), ci95=[round(ci[0], 2), round(ci[1], 2)], t=round(t, 2), p=float(p1),
          reject=bool(p1 < 0.05))
print(r1)

# %% [markdown]
# ## Hypothesis pair 2 (chi-square)
# **H0:** the share of loss-making orders (net profit <= 0) is the same for orders of 5,000-9,999 tenge and 10,000+ tenge.
# **H1:** the shares are different.

# %%
sub = df[df.order_band.isin(["5-10k", "10k+"])]
tab = pd.crosstab(sub.order_band.astype(str), sub.loss_flag)
chi2, p2, dof, _ = stats.chi2_contingency(tab)
sh = sub.groupby(sub.order_band.astype(str)).loss_flag.mean() * 100
r2 = dict(n_5_10k=int((sub.order_band == "5-10k").sum()), n_10k=int((sub.order_band == "10k+").sum()),
          loss_share_5_10k=round(sh["5-10k"], 1), loss_share_10k=round(sh["10k+"], 1),
          chi2=round(chi2, 2), dof=int(dof), p=float(p2), reject=bool(p2 < 0.05))
print(r2)

# %% [markdown]
# ## Chart and results file

# %%
g = df.groupby("order_band", observed=True).agg(n=("order_id", "count"), margin=("net_margin_pct", "mean"),
                                                 delivery=("delivery_share_pct", "mean"), loss=("loss_flag", "mean"))
g["loss"] *= 100
fig, ax = plt.subplots(1, 2, figsize=(8, 3))
g.margin.plot.bar(ax=ax[0], color="#2a6f97"); ax[0].set_title("Mean net margin per order, %"); ax[0].set_xlabel("")
g.loss.plot.bar(ax=ax[1], color="#c1121f"); ax[1].set_title("Loss-making orders, %"); ax[1].set_xlabel("")
for x in ax: x.tick_params(axis="x", rotation=0)
plt.tight_layout(); plt.savefig("chart_margin_by_order_size.png", dpi=150)
print(g.round(1))
json.dump({"pair1": r1, "pair2": r2, "clean_rows": len(df), "raw_rows": len(raw),
           "by_band": g.round(2).reset_index().astype({"order_band": str}).to_dict("records")},
          open("results.json", "w"), indent=1, ensure_ascii=False)
open("cleaning_log.txt", "w", encoding="utf-8").write("\n".join(log))
