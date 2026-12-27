"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    d = pd.read_csv(Path(__file__).parent / "data" / "dashboard.csv.gz", parse_dates=["ist"])
    d["hour_band"] = pd.cut(d.hour, [-1, 3, 5, 11, 17, 21, 23],
                            labels=["00-04 night", "04-06", "06-12", "12-18", "18-22", "22-24"]).astype(str)
    d["margin"] = d.net_revenue - d.rider_cost - d.packaging_cost - d.store_cost
    return d

def kpis(g):
    per_cust = g.customer_id.value_counts()
    return pd.Series({"Orders": len(g), "GMV (INR)": g.gmv.sum(), "AOV (INR)": g.gmv.mean(),
                      "Margin per order (INR)": g.margin.mean(), "Repeat rate %": 100 * (per_cust >= 2).mean(),
                      "On-time %": 100 * g.on_time.mean()})

def table(df, by):
    return pd.DataFrame({k: kpis(g) for k, g in df.groupby(by)}).T.round(2)

d = load()
st.title("Zippto Night Owl")
st.caption("Cleaned, delivered orders. Times in IST. Night = 00:00-04:00; night launched 28 Sep 2026 (week 9).")

f = st.sidebar
cities = f.multiselect("City", sorted(d.city.unique()))
bands = f.multiselect("Hour band", ["00-04 night", "04-06", "06-12", "12-18", "18-22", "22-24"])
weeks = f.slider("Week", 1, 16, (9, 16))
groups = f.multiselect("Experiment group (assigned 28 Sep)", ["control", "free_delivery"])

x = d[d.week.between(*weeks)]
if cities: x = x[x.city.isin(cities)]
if bands: x = x[x.hour_band.isin(bands)]
if groups: x = x[x.experiment_group.isin(groups)]
if x.empty:
    st.warning("No orders match these filters.")
    st.stop()

k = kpis(x)
for col, (name, value) in zip(st.columns(6), k.items()):
    col.metric(name, f"{value:,.0f}" if name in ("Orders", "GMV (INR)") else f"{value:,.1f}")
st.caption("Repeat rate = customers with 2+ orders in the current selection. Margin includes night store cost, "
           "spread over each store-night's orders (every store-night had orders), so a group or hour filter "
           "carries its orders' share. On-time is against the promise (15 min at night, 10 min by day).")

st.subheader("By week")
w = table(x, "week")
left, right = st.columns(2)
for i, m in enumerate(w.columns):
    box = left if i % 2 == 0 else right
    box.caption(m)
    box.line_chart(w[[m]], height=220)

st.subheader("Drill down: city, then store, then orders")
st.dataframe(table(x, "city"))
city = st.selectbox("City to open", sorted(x.city.unique()))
cx = x[x.city == city]
st.dataframe(table(cx, "store_id"))
store = st.selectbox("Store to open", sorted(cx.store_id.unique()))
sx = cx[cx.store_id == store]
st.dataframe(table(sx, "hour_band"))
st.caption(f"Latest 500 of {len(sx):,} orders")
st.dataframe(sx.sort_values("ist", ascending=False).head(500)[
    ["order_id", "ist", "customer_id", "experiment_group", "gmv", "discount", "refund", "net_revenue",
     "rider_cost", "store_cost", "margin", "on_time"]], hide_index=True)

st.subheader("Night margin by experiment group")
n = x[x.is_night == 1]
if n.empty:
    st.info("The selection has no night orders.")
else:
    st.dataframe(table(n, "experiment_group"))
