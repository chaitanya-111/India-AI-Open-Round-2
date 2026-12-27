import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")

CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
BANDS = ["Night 00–04", "Morning 04–12", "Afternoon 12–17", "Evening 17–22", "Late 22–24"]
GROUPS = {"free_delivery": "Free delivery", "control": "Control"}
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
CITY_COLORS = dict(zip(CITIES, [BLUE, ORANGE, AQUA, YELLOW]))
LAUNCH_WEEK = 9
METRICS = {  # label: (column, number format)
    "Orders": ("orders", ",.0f"),
    "GMV (₹)": ("gmv", ",.0f"),
    "AOV (₹)": ("aov", ",.2f"),
    "Margin per order (₹)": ("margin", ",.2f"),
    "Repeat rate (%)": ("repeat", ".1f"),
    "On-time (%)": ("on_time", ".1f"),
}


@st.cache_data
def load():
    o = pd.read_parquet("dashboard_data/orders.parquet")
    o["margin"] = o.margin_before_store - o.store_cost
    o["band"] = pd.cut(o.hour, [-1, 3, 11, 16, 21, 23], labels=BANDS).astype(str)
    o["group"] = o.experiment_group.map(GROUPS)
    o["window"] = o.is_night.map({True: "Night", False: "Day"})
    u = pd.read_parquet("dashboard_data/users.parquet")
    u["group"] = u.experiment_group.map(GROUPS)
    return o, u


def summarise(df, by):
    """The six core metrics, one row per value of `by`."""
    out = df.groupby(by, observed=True).agg(
        orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
        margin=("margin", "mean"), on_time=("on_time", "mean"))
    out["on_time"] *= 100
    by_list = [by] if isinstance(by, str) else by
    per_customer = df.groupby(by_list + ["customer_id"], observed=True).size()
    out["repeat"] = (per_customer >= 2).groupby(level=list(range(len(by_list)))).mean() * 100
    return out.reset_index()


def rupees(x):
    sign = "−" if x < 0 else ""
    x = abs(x)
    if x >= 1e7:
        return f"{sign}₹{x / 1e7:.2f} Cr"
    if x >= 1e5:
        return f"{sign}₹{x / 1e5:.2f} L"
    return f"{sign}₹{x:,.2f}"


def table(df, first_col, first_label, **kwargs):
    show = df[[first_col, "orders", "gmv", "aov", "margin", "repeat", "on_time"]]
    return st.dataframe(show, hide_index=True, width="stretch", column_config={
        first_col: first_label,
        "orders": st.column_config.NumberColumn("Orders", format="localized"),
        "gmv": st.column_config.NumberColumn("GMV (₹)", format="localized"),
        "aov": st.column_config.NumberColumn("AOV (₹)", format="%.2f"),
        "margin": st.column_config.NumberColumn("Margin per order (₹)", format="%.2f"),
        "repeat": st.column_config.NumberColumn("Repeat rate (%)", format="%.1f"),
        "on_time": st.column_config.NumberColumn("On-time (%)", format="%.1f"),
    }, **kwargs)


def line(df, x, y, y_title, fmt, color=None, domain=None, colors=None):
    enc = dict(
        x=alt.X(f"{x}:O", title="Week", axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{y}:Q", title=y_title, axis=alt.Axis(format="~s" if "," in fmt else fmt, tickCount=5)),
        tooltip=[alt.Tooltip(f"{x}:O", title="Week"), alt.Tooltip(f"{y}:Q", title=y_title, format=fmt)])
    if color:
        enc["color"] = alt.Color(f"{color}:N", title=None, legend=alt.Legend(orient="top"),
                                 scale=alt.Scale(domain=domain, range=colors))
        enc["tooltip"].insert(0, alt.Tooltip(f"{color}:N", title="Series"))
    else:
        enc["color"] = alt.value(BLUE)
    return alt.Chart(df).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=60)).encode(**enc)


orders, users = load()

st.title("Zippto Night Owl")
st.caption("Cleaned, delivered orders, 3 August to 22 November 2026, in IST. "
           "Night is 00:00 to 04:00. Night delivery launched in week 9 (28 September).")

f1, f2, f3, f4 = st.columns([1.3, 1.3, 1.3, 1])
city = f1.multiselect("City", CITIES, placeholder="All cities")
band = f2.multiselect("Hour band", BANDS, placeholder="All hours")
weeks = f3.slider("Weeks", 1, 16, (LAUNCH_WEEK, 16))
group = f4.selectbox("Experiment group", ["All", *GROUPS.values()])

in_scope = orders.week.between(*weeks)
if city:
    in_scope &= orders.city.isin(city)
exp_base = orders[in_scope & orders.is_night]  # experiment tab ignores hour and group filters
if band:
    in_scope &= orders.band.isin(band)
if group != "All":
    in_scope &= orders.group == group
df = orders[in_scope]

overview, drill, experiment, notes = st.tabs(["Overview", "Drill-down", "Experiment", "Definitions"])

with overview:
    if df.empty:
        st.info("No orders match these filters. Night orders only exist from week 9.")
    else:
        t = summarise(df.assign(all="All"), "all").iloc[0]
        k = st.columns(6)
        k[0].metric("Orders", f"{t.orders:,.0f}")
        k[1].metric("GMV", rupees(t.gmv))
        k[2].metric("AOV", rupees(t.aov))
        k[3].metric("Margin per order", rupees(t.margin))
        k[4].metric("Repeat rate", f"{t['repeat']:.1f}%")
        k[5].metric("On-time", f"{t.on_time:.1f}%")

        st.subheader("Night against day")
        table(summarise(df, "window").sort_values("window", ascending=False), "window", "Window")

        st.subheader("Weekly trend")
        c1, c2 = st.columns(2)
        metric = c1.selectbox("Metric", list(METRICS), index=3)
        split = c2.selectbox("Split by", ["Night and day", "City", "Nothing"])
        col, fmt = METRICS[metric]
        if split == "Nothing":
            chart = line(summarise(df, "week"), "week", col, metric, fmt)
        elif split == "City":
            chart = line(summarise(df, ["week", "city"]), "week", col, metric, fmt,
                         "city", CITIES, list(CITY_COLORS.values()))
        else:
            chart = line(summarise(df, ["week", "window"]), "week", col, metric, fmt,
                         "window", ["Night", "Day"], [BLUE, ORANGE])
        st.altair_chart(chart.properties(height=320), width="stretch")

        st.subheader("Margin per order by hour band and city (₹)")
        heat = summarise(df, ["band", "city"])
        base = alt.Chart(heat).encode(
            x=alt.X("band:N", sort=BANDS, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("city:N", sort=CITIES, title=None),
            tooltip=["city", "band", alt.Tooltip("orders:Q", format=","),
                     alt.Tooltip("margin:Q", title="Margin per order (₹)", format=".2f")])
        limit = max(1, heat.margin.abs().max())
        cells = base.mark_rect(stroke="white", strokeWidth=2).encode(color=alt.Color(
            "margin:Q", legend=None, scale=alt.Scale(
                domain=[-limit, 0, limit], range=["#f08c8c", "#efefef", "#84b9f3"])))
        text = base.mark_text(color="#191919", fontSize=14).encode(text=alt.Text("margin:Q", format=".2f"))
        st.altair_chart((cells + text).properties(height=220), width="stretch")

with drill:
    st.caption("Tick a city to see its stores, then tick a store to see its hours and weeks.")
    if df.empty:
        st.info("No orders match these filters.")
    else:
        by_city = summarise(df, "city").sort_values("margin").reset_index(drop=True)
        pick = table(by_city, "city", "City", on_select="rerun", selection_mode="single-row", key="pick_city")
        rows = [r for r in pick.selection.rows if r < len(by_city)]
        if rows:
            chosen_city = by_city.city[rows[0]]
            st.subheader(f"Stores in {chosen_city}")
            in_city = df[df.city == chosen_city]
            by_store = summarise(in_city, "store_id").sort_values("margin").reset_index(drop=True)
            pick2 = table(by_store, "store_id", "Store", on_select="rerun",
                          selection_mode="single-row", key=f"pick_store_{chosen_city}")
            rows2 = [r for r in pick2.selection.rows if r < len(by_store)]
            if rows2:
                store = by_store.store_id[rows2[0]]
                one = df[df.store_id == store]
                a, b = st.columns(2)
                a.subheader(f"{store} by hour")
                bars = alt.Chart(summarise(one, "hour")).mark_bar(color=BLUE, cornerRadiusEnd=4).encode(
                    x=alt.X("hour:O", title="Hour (IST)", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("margin:Q", title="Margin per order (₹)", axis=alt.Axis(tickCount=5)),
                    tooltip=["hour", alt.Tooltip("orders:Q", format=","),
                             alt.Tooltip("margin:Q", title="Margin per order (₹)", format=".2f")])
                a.altair_chart(bars.properties(height=280), width="stretch")
                b.subheader(f"{store} by week")
                b.altair_chart(line(summarise(one, "week"), "week", "orders", "Orders", ",.0f")
                               .properties(height=280), width="stretch")
                table(summarise(one, "hour"), "hour", "Hour (IST)")

with experiment:
    st.caption("Night orders and night margin per assigned user, including users who never ordered. "
               "Uses the city and week filters only.")
    pool = users[users.city.isin(city)] if city else users
    size = pool.groupby("group").users.sum()
    e = exp_base[exp_base.week >= LAUNCH_WEEK]
    if e.empty:
        st.info("The experiment started in week 9. Include weeks from 9 onwards.")
    else:
        rate = e.groupby("group").size() / size
        conv = e.groupby("group").customer_id.nunique() / size * 100
        marg = e.groupby("group").margin_before_store.sum() / size
        F, C = GROUPS.values()
        res = pd.DataFrame({
            "Per assigned user": ["Assigned users", "Night orders", "Placed any night order (%)",
                                  "Night margin before store cost (₹)"],
            F: [f"{size[F]:,}", f"{rate[F]:.3f}", f"{conv[F]:.1f}", f"{marg[F]:.2f}"],
            C: [f"{size[C]:,}", f"{rate[C]:.3f}", f"{conv[C]:.1f}", f"{marg[C]:.2f}"],
            "Lift": ["", *[f"{100 * (s[F] / s[C] - 1):+.1f}%" for s in (rate, conv, marg)]]})
        st.dataframe(res, hide_index=True, width="stretch")
        wk = e.groupby(["week", "group"]).size().rename("n").reset_index()
        wk["rate"] = wk.n / wk.group.map(size)
        st.subheader("Night orders per assigned user, by week")
        st.altair_chart(line(wk, "week", "rate", "Night orders per user", ".3f", "group", [F, C], [BLUE, ORANGE])
                        .properties(height=320), width="stretch")
        st.caption("Confidence intervals and significance tests are in experiment.py and the report.")

with notes:
    st.markdown("""
- **GMV** is before refunds. **AOV** is GMV divided by orders.
- **Margin per order** = 22% of (GMV − discount) + delivery fee − rider cost for that hour − ₹7 packaging − night store cost.
- **Night store cost** is ₹2,300 per night-enabled store per night, spread over that store-night's orders. The cost sheet has no daytime store cost, so day margins look better than they really are.
- **Refunds** are not deducted from margin, because the cost sheet's formula leaves them out.
- **Repeat rate** is the share of customers with at least one order in the current filters who placed two or more in the same filters.
- **On-time** means delivered within the promised minutes.
""")
