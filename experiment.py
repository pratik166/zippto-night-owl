"""M4: free delivery vs control. Unit of analysis = assigned customer (all 42,000, including non-orderers)."""
import sqlite3
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
import statsmodels.formula.api as smf
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).parent; OUT = ROOT / "outputs"
con = sqlite3.connect(ROOT / "zippto.db")
o = pd.read_sql("SELECT * FROM orders", con)
a = pd.read_sql("SELECT * FROM experiment_assignment", con)
c = pd.read_sql("SELECT * FROM customers", con)

u = a.merge(c, on="customer_id").set_index("customer_id")
u["treat"] = (u.experiment_group == "free_delivery").astype(int)
pre, post = o[o.since_launch == 0], o[o.since_launch == 1]
night, day = post[post.is_night == 1], post[post.is_night == 0]
o["var_cm"] = o.net_revenue - o.rider_cost - o.packaging_cost
post, night, day = o[o.since_launch == 1], o[(o.since_launch == 1) & (o.is_night == 1)], o[(o.since_launch == 1) & (o.is_night == 0)]

def per_user(df, col=None):
    g = df.groupby("customer_id")
    return (g.size() if col is None else g[col].sum()).reindex(u.index, fill_value=0)

u["pre_orders"] = per_user(pre); u["pre_gmv"] = per_user(pre, "gmv")
u["night_conv"] = (per_user(night) > 0).astype(int)
u["night_orders"] = per_user(night); u["day_orders"] = per_user(day); u["all_orders"] = per_user(post)
u["night_var_cm"] = per_user(night, "var_cm"); u["all_var_cm"] = per_user(post, "var_cm")
u["all_var_cm_net_refunds"] = u.all_var_cm - per_user(post, "refund")
u["tenure_days"] = (pd.Timestamp("2026-09-28") - pd.to_datetime(u.signup_date)).dt.days
T, Ctl = u[u.treat == 1], u[u.treat == 0]

# 1. Randomisation
n_t, n_c = len(T), len(Ctl)
srm_p = stats.chisquare([n_t, n_c]).pvalue
bal = []
for col in ["pre_orders", "pre_gmv", "tenure_days"]:
    smd = (T[col].mean() - Ctl[col].mean()) / np.sqrt((T[col].var() + Ctl[col].var()) / 2)
    bal.append((col, Ctl[col].mean(), T[col].mean(), smd, stats.ttest_ind(T[col], Ctl[col], equal_var=False).pvalue))
bal = pd.DataFrame(bal, columns=["covariate", "control", "free_delivery", "std_mean_diff", "p"])
city_p = stats.chi2_contingency(pd.crosstab(u.city, u.treat)).pvalue
bal.to_csv(OUT / "exp_balance.csv", index=False)
print(f"n control={n_c} free={n_t} SRM p={srm_p:.3f} city chi2 p={city_p:.3f}\n{bal.to_string(index=False)}")
pd.DataFrame([{"control": n_c, "free_delivery": n_t, "srm_p": srm_p, "city_p": city_p}]).to_csv(OUT / "exp_srm.csv", index=False)

# 2. Effects (difference in means, Welch 95% CI)
def diff(x, y):
    d = x.mean() - y.mean(); se = np.sqrt(x.var() / len(x) + y.var() / len(y))
    return d, d - 1.96 * se, d + 1.96 * se, 2 * stats.norm.sf(abs(d / se))

rows = []
for label, col in [("Night conversion (share with 1+ night order)", "night_conv"), ("Night orders per user", "night_orders"),
                   ("Day orders per user", "day_orders"), ("All orders per user", "all_orders"),
                   ("Night variable margin per user, INR", "night_var_cm"), ("All-hours variable margin per user, INR", "all_var_cm"),
                   ("Same, refunds deducted, INR", "all_var_cm_net_refunds")]:
    d, lo, hi, p = diff(T[col], Ctl[col])
    rows.append((label, Ctl[col].mean(), T[col].mean(), d, lo, hi, p, 100 * d / Ctl[col].mean()))

# Per-order metrics: cluster standard errors on the customer
n = night.copy(); n["treat"] = (n.experiment_group == "free_delivery").astype(int)
n["cm"] = n.var_cm - n.store_cost
for label, col in [("Night AOV, INR", "gmv"), ("Night variable margin per order, INR", "var_cm"),
                   ("Night margin per order after store cost, INR", "cm")]:
    m = smf.ols(f"{col} ~ treat", n).fit(cov_type="cluster", cov_kwds={"groups": n.customer_id})
    lo, hi = m.conf_int().loc["treat"]; base = m.params["Intercept"]; d = m.params["treat"]
    rows.append((label, base, base + d, d, lo, hi, m.pvalues["treat"], 100 * d / abs(base)))
eff = pd.DataFrame(rows, columns=["metric", "control", "free_delivery", "diff", "ci_low", "ci_high", "p", "lift_pct"])
eff.to_csv(OUT / "exp_effects.csv", index=False)
print("\n" + eff.to_string(index=False))

# 2b. Same per-user effects adjusted for tenure (imbalanced), pre-period orders and city
adj = []
for col in ["night_conv", "night_orders", "all_orders", "night_var_cm", "all_var_cm"]:
    m = smf.ols(f"{col} ~ treat + tenure_days + pre_orders + C(city)", u).fit(cov_type="HC1")
    adj.append((col, m.params["treat"], *m.conf_int().loc["treat"], m.pvalues["treat"]))
adj = pd.DataFrame(adj, columns=["metric", "adj_diff", "ci_low", "ci_high", "p"])
adj.to_csv(OUT / "exp_adjusted.csv", index=False); print("\n" + adj.to_string(index=False))

# 3. Novelty
weeks = sorted(night.week.unique()); wk = []; long = []
for w in weeks:
    y = per_user(night[night.week == w])
    d, lo, hi, p = diff(y[u.treat == 1], y[u.treat == 0]); base = y[u.treat == 0].mean()
    wk.append((w, base, y[u.treat == 1].mean(), 100 * d / base, 100 * lo / base, 100 * hi / base, p))
    long.append(pd.DataFrame({"cid": u.index, "y": y.values, "treat": u.treat.values, "w": w - weeks[0]}))
wk = pd.DataFrame(wk, columns=["week", "control", "free_delivery", "lift_pct", "ci_low_pct", "ci_high_pct", "p"])
wk.to_csv(OUT / "exp_weekly.csv", index=False)
L = pd.concat(long)
m = smf.ols("y ~ treat * w", L).fit(cov_type="cluster", cov_kwds={"groups": L.cid})
slope = pd.DataFrame([{"interaction_per_week": m.params["treat:w"], "ci_low": m.conf_int().loc["treat:w", 0],
                       "ci_high": m.conf_int().loc["treat:w", 1], "p": m.pvalues["treat:w"]}])
slope.to_csv(OUT / "exp_novelty_trend.csv", index=False)
print("\n" + wk.to_string(index=False) + "\n" + slope.to_string(index=False))

# 4. Habit: of users with a night order in weeks 9-10, share ordering at night again in weeks 15-16
early = set(night[night.week.isin([9, 10])].customer_id); late = set(night[night.week.isin([15, 16])].customer_id)
h = u[u.index.isin(early)]
hab = h.assign(back=h.index.isin(late)).groupby("experiment_group").back.agg(["size", "mean"]).reset_index()
hab.to_csv(OUT / "exp_retention.csv", index=False); print("\n" + hab.to_string(index=False))

# 5. Scenarios, 8-week night contribution (scales each arm's behaviour to all 42,000 users)
store = pd.read_sql("SELECT city, sum(cost) AS cost FROM night_store_cost GROUP BY city", con).set_index("city").cost
def scen(arm, cities, weeks_=None):
    x = night[(night.experiment_group == arm) & night.city.isin(cities)]
    share = (u.experiment_group == arm).mean()
    if weeks_: x = x[x.week.isin(weeks_)]
    mult = (8 / len(weeks_)) if weeks_ else 1
    return x.var_cm.sum() * mult / share - store[list(cities)].sum()
allc = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]; big = ["Bengaluru", "Mumbai"]
sc = [("Actual (50/50 split), all four cities", night.var_cm.sum() - store.sum())]
for lab, arm, cs in [("Free delivery for all, four cities", "free_delivery", allc), ("Rs 25 fee for all, four cities", "control", allc),
                     ("Rs 25 fee, Bengaluru and Mumbai only", "control", big)]:
    sc.append((lab, scen(arm, cs)))
sc.append(("Rs 25 fee, Bengaluru and Mumbai, demand at weeks 13-16 rate", scen("control", big, [13, 14, 15, 16])))
for city in allc:
    sc.append((f"Rs 25 fee, {city} only", scen("control", [city])))
sc = pd.DataFrame(sc, columns=["scenario", "night_cm_8_weeks_inr"]); sc.to_csv(OUT / "scenarios.csv", index=False)
print("\n" + sc.to_string(index=False))
x = night[(night.experiment_group == "control") & night.city.isin(big)].groupby("city").var_cm.agg(["mean", "size"])
x["orders_per_store_night"] = x["size"] / (u.experiment_group == "control").mean() / 224
x["breakeven"] = 2300 / x["mean"]; x.to_csv(OUT / "breakeven.csv"); print(x)

# Refund sensitivity: same fee-paying scenarios if the whole refunded amount is a loss
rs = []
for lab, cs in [("Bengaluru only", ["Bengaluru"]), ("Mumbai only", ["Mumbai"]), ("Bengaluru and Mumbai", big), ("All four cities", allc)]:
    x = night[(night.experiment_group == "control") & night.city.isin(cs)]
    share = (u.experiment_group == "control").mean()
    rs.append((lab, scen("control", cs), scen("control", cs) - x.refund.sum() / share))
pd.DataFrame(rs, columns=["scope", "cost_sheet_basis", "refunds_deducted"]).to_csv(OUT / "scenarios_refunds.csv", index=False)
print(pd.DataFrame(rs))

# Charts
fig, ax = plt.subplots(figsize=(7, 3))
ax.errorbar(wk.week, wk.lift_pct, yerr=[wk.lift_pct - wk.ci_low_pct, wk.ci_high_pct - wk.lift_pct], fmt="o-", color="#1f5fbf", capsize=3)
ax.axhline(0, color="grey", lw=.8); ax.set_xlabel("Week of data"); ax.set_ylabel("Lift, %")
ax.set_title("Free-delivery lift in night orders per user (95% CI)")
fig.tight_layout(); fig.savefig(OUT / "novelty.png", dpi=180)
