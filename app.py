"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
import pandas as pd, plotly.express as px, streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
BLUE, ORANGE = "#2a78d6", "#eb6834"
COLORS = {"night": ORANGE, "day": BLUE}
BANDS = ["00-04", "04-06", "06-12", "12-18", "18-22", "22-24"]

@st.cache_data
def load():
    d = pd.read_parquet("outputs/orders_clean.parquet")
    d["hour_band"] = pd.cut(d.hr, [-1, 3, 5, 11, 17, 21, 23], labels=BANDS).astype(str)
    d["week"] = pd.to_datetime(d.week).dt.date
    d["on_time"] = d.delivered_minutes <= d.promised_minutes
    return d
d = load()

st.title("Zippto Night Owl: does night delivery pay?")
st.caption("Cleaned, delivered orders. Night = 00:00-04:00 IST. Margin includes night store cost.")

s = st.sidebar
s.header("Filters")
cities = s.multiselect("City", sorted(d.city.unique()), placeholder="All")
bands = s.multiselect("Hour band (IST)", [b for b in BANDS if b in set(d.hour_band)], placeholder="All")
weeks = sorted(d.week.unique())
launch = pd.Timestamp("2026-09-28").date()
w0, w1 = s.select_slider("Week starting", options=weeks, value=(launch, weeks[-1]))
group = s.selectbox("Experiment group", ["All", "free_delivery", "control"])

f = d[d.week.between(w0, w1)]
if cities: f = f[f.city.isin(cities)]
if bands: f = f[f.hour_band.isin(bands)]
if group != "All": f = f[f.experiment_group == group]
if f.empty:
    st.warning("No orders match these filters."); st.stop()

def kpis(x):
    per_cust = x.groupby("customer_id").size()
    return {"Orders": f"{len(x):,}", "GMV (Rs lakh)": f"{x.gmv.sum()/1e5:,.1f}", "AOV (Rs)": f"{x.gmv.mean():,.2f}",
            "Margin per order (Rs)": f"{x.cm.mean():,.2f}", "Repeat rate": f"{(per_cust >= 2).mean():.2%}",
            "On-time": f"{x.on_time.mean():.2%}"}

def row(label, x):
    st.subheader(label)
    for col, (k, v) in zip(st.columns(6), kpis(x).items()):
        col.metric(k, v)

row("All selected orders", f)
for p in ["night", "day"]:
    if (f.period == p).any():
        row(p.title(), f[f.period == p])
st.caption("Repeat rate = share of customers in the selection with 2 or more orders in it.")

def chart(fig, title):
    fig.update_layout(title=title, legend_title_text="", margin=dict(t=50, b=10), height=360)
    st.plotly_chart(fig, width="stretch")

a, b = st.columns(2)
wk = f.groupby(["week", "period"]).agg(orders=("cm", "size"), margin=("cm", "mean")).reset_index()
with a: chart(px.line(wk, x="week", y="margin", color="period", color_discrete_map=COLORS, markers=True,
                      labels={"margin": "Rs per order", "week": ""}), "Margin per order by week")
with b: chart(px.line(wk, x="week", y="orders", color="period", color_discrete_map=COLORS, markers=True,
                      labels={"orders": "Orders", "week": ""}), "Orders by week")
a, b = st.columns(2)
city = f.groupby(["city", "period"]).cm.mean().reset_index()
with a: chart(px.bar(city, x="city", y="cm", color="period", barmode="group", color_discrete_map=COLORS,
                     labels={"cm": "Rs per order", "city": ""}), "Margin per order by city")
hb = f.groupby("hour_band").cm.mean().reset_index()
with b: chart(px.bar(hb, x="hour_band", y="cm", category_orders={"hour_band": BANDS},
                     color_discrete_sequence=[BLUE], labels={"cm": "Rs per order", "hour_band": "IST"}).update_xaxes(type="category"), "Margin per order by hour band")
night = f[(f.period == "night") & f.since_launch]
if not night.empty:
    g = night.groupby(["week", "experiment_group"]).size().reset_index(name="orders")
    size = pd.read_parquet("outputs/experiment.parquet").experiment_group.value_counts()
    g["per_user"] = g.orders / g.experiment_group.map(size)
    chart(px.line(g, x="week", y="per_user", color="experiment_group", markers=True,
                  color_discrete_map={"free_delivery": ORANGE, "control": BLUE},
                  labels={"per_user": "Night orders per assigned user", "week": ""}),
          "Experiment: the free-delivery lift fades")
    if cities or bands:
        st.caption("Per-user values here divide by all users in the group, not only the filtered ones.")

st.header("Drill down: city, then store, then orders")
c = st.selectbox("Choose a city", sorted(f.city.unique()))
x = f[f.city == c]
def summary(g):
    return g.agg(orders=("cm", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
                 margin_per_order=("cm", "mean"), total_margin=("cm", "sum"), on_time=("on_time", "mean")).round(2)
st.dataframe(summary(x.groupby(["store_id", "period"])), width="stretch")
store = st.selectbox("Choose a store", sorted(x.store_id.unique()))
cols = ["order_id", "created_ist", "period", "gmv", "discount", "delivery_fee", "rider_cost", "store_cost", "cm", "delivered_minutes", "refund", "experiment_group"]
o = x[x.store_id == store][cols].sort_values("created_ist", ascending=False)
st.caption(f"{len(o):,} orders; showing the latest 500.")
st.dataframe(o.head(500), width="stretch", hide_index=True)
