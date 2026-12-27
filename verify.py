"""Independent pandas re-implementation of the 12 answers, compared with the SQL outputs."""
from pathlib import Path
import json
import numpy as np, pandas as pd

R = Path(__file__).parent; raw = R / "data" / "raw"; out = lambda n: pd.read_csv(R / "outputs" / f"{n}.csv")
d = pd.read_csv(raw / "orders.csv.gz")
utc = d.created_at.str.endswith("Z")
d["ts"] = pd.to_datetime(d.created_at.str.replace("T", " ").str.rstrip("Z")) + pd.to_timedelta(np.where(utc, 330, 0), unit="min")
u = d.drop_duplicates("order_id")
o = u[(u.status == "DELIVERED") & ~u.is_test].copy()
ref = u[u.status == "REFUNDED"]
o["refund"] = o.order_id.map(pd.Series(-ref.gmv.values, index=ref.order_id.str[:-2])).fillna(0)
o["city"] = o.store_id.map(pd.read_csv(raw / "stores.csv").set_index("store_id").city)
p = o[o.ts >= "2026-09-28"].copy(); p["night"] = p.ts.dt.hour < 4
cs = json.loads((raw / "cost_sheet.json").read_text())
rider = pd.read_csv(raw / "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
p["var"] = cs["gross_margin_on_goods"] * (p.gmv - p.discount) + p.delivery_fee - p.ts.dt.hour.map(rider) - cs["packaging_cost_per_order"]
store = 16 * p.ts.dt.date.nunique() * cs["night_store_cost_per_store_per_night_inr"]
n, day = p[p.night], p[~p.night]
a = pd.read_csv(raw / "experiment_assignment.csv")
rate = n.customer_id.map(a.set_index("customer_id").experiment_group).value_counts() / a.experiment_group.value_counts()
city_cm = (n.groupby("city")["var"].sum() - 4 * p.ts.dt.date.nunique() * 2300) / n.groupby("city").size()

checks = {
 1: (len(o), out("q01_delivered_orders").iloc[0, 0]),
 2: ((p.gmv - p.refund).groupby(p.city).sum().sort_values(ascending=False).round(0).tolist(), out("q02_net_gmv_by_city").net_gmv.round(0).tolist()),
 3: (round(100 * p.night.mean(), 2), out("q03_night_share").night_share_pct[0]),
 4: ([round(n.gmv.mean(), 2), round(day.gmv.mean(), 2)], out("q04_aov").aov.tolist()),
 5: ([round(100 * (x.delivered_minutes <= x.promised_minutes).mean(), 2) for x in (n, day)], out("q05_on_time").on_time_pct.tolist()),
 6: ([round((n["var"].sum() - store) / len(n), 2), round(day["var"].mean(), 2)], out("q06_cm_per_order").cm_per_order.tolist()),
 7: (city_cm.idxmin(), out("q07_night_cm_by_city").city[0]),
 8: (round(100 * (n.customer_id.value_counts() >= 2).mean(), 2), out("q08_night_repeat").night_repeat_pct[0]),
 9: ([round(100 * x.refund.sum() / x.gmv.sum(), 2) for x in (n, day)], out("q09_refund_rate").refund_rate_pct.tolist()),
 10: (len(d) - len(u), out("q10_duplicates_removed").duplicate_rows_removed[0]),
 11: (int(utc.sum()), out("q11_utc_rows").utc_rows[0]),
 12: ([round(rate["free_delivery"], 4), round(rate["control"], 4)], out("q12_experiment_frequency").night_orders_per_user.tolist()),
}
bad = [q for q, (x, y) in checks.items() if x != y]
for q, (x, y) in checks.items(): print(q, "OK " if x == y else "DIFF", x, "| sql:", y)
assert not bad, f"mismatch in {bad}"
