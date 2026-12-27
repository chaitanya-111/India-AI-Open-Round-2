"""Bonus analyses: (1) do night users order more in the day, (2) 4-week night forecast.
Run after answers.py."""
import math
import duckdb
import numpy as np
import pandas as pd

con = duckdb.connect("zippto.duckdb")

# ---------- 1. Do night users order more during the day too? ----------
users = con.sql("""
    SELECT e.customer_id, e.experiment_group AS grp,
           count(o.order_id) FILTER (NOT o.is_since_launch)                AS day_before,
           count(o.order_id) FILTER (o.is_since_launch AND NOT o.is_night) AS day_after,
           count(o.order_id) FILTER (o.is_since_launch AND o.is_night)     AS night_orders
    FROM read_csv('data/experiment_assignment.csv') e
    LEFT JOIN clean_orders o USING (customer_id)
    GROUP BY ALL
""").df()
users["change"] = users.day_after - users.day_before


def diff(a, b):
    d = a.mean() - b.mean()
    se = math.sqrt(a.var() / len(a) + b.var() / len(b))
    return f"{d:+.3f} (95% CI {d - 1.96 * se:+.3f} to {d + 1.96 * se:+.3f}, p={math.erfc(abs(d / se) / math.sqrt(2)):.2f})"


night = users[users.night_orders > 0]
other = users[users.night_orders == 0]
print("\n1. Day orders per user, 8 weeks before and after launch")
for name, g in [("Night users", night), ("Other users", other)]:
    print(f"   {name:12s} n={len(g):6,}  before {g.day_before.mean():.3f}  after {g.day_after.mean():.3f}  change {g.change.mean():+.3f}")
print("   Extra change for night users:", diff(night.change, other.change))
free, ctrl = users[users.grp == "free_delivery"], users[users.grp == "control"]
print("   Randomised check, day orders after launch, free delivery - control:", diff(free.day_after, ctrl.day_after))

# ---------- 2. Four-week night demand forecast ----------
DAYS = 28
daily = con.sql("""
    SELECT CAST(o.created_ist AS DATE) AS day, o.city, e.experiment_group AS grp, count(*) AS n
    FROM clean_orders o
    JOIN read_csv('data/experiment_assignment.csv') e USING (customer_id)
    WHERE o.is_since_launch AND o.is_night
    GROUP BY ALL
""").df()
total = daily.groupby("day").n.sum().sort_index().to_numpy(float)

methods = {
    "Average of last 14 days": lambda y: np.full(DAYS, y[-14:].mean()),
    "Average of last 28 days": lambda y: np.full(DAYS, y[-28:].mean()),
    "Straight-line trend": lambda y: np.polyval(np.polyfit(np.arange(len(y)), y, 1), np.arange(len(y), len(y) + DAYS)),
    "Repeat last week": lambda y: np.tile(y[-7:], 4),
}
print("\n2. Backtest: fit on weeks 1-4, predict weeks 5-8")
train, test = total[:28], total[28:]
for name, f in methods.items():
    p = f(train)
    print(f"   {name:25s} daily error (MAPE) {100 * np.mean(abs(p - test) / test):4.1f}%   "
          f"4-week total {100 * (p.sum() / test.sum() - 1):+5.1f}%")

# Both scenarios use the last 28 days. "Fee for all" scales the control group up to everyone.
city_users = con.sql("""
    SELECT c.city, count(*) AS all_users,
           count(*) FILTER (e.experiment_group = 'control') AS control_users
    FROM read_csv('data/experiment_assignment.csv') e
    JOIN read_csv('data/customers.csv') c USING (customer_id)
    GROUP BY c.city
""").df().set_index("city")
recent = daily[daily.day > daily.day.max() - pd.Timedelta(days=DAYS)]
rows = []
for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
    r = recent[recent.city == city]
    now = r.n.sum()
    control = r[r.grp == "control"].n.sum()
    scale = city_users.all_users[city] / city_users.control_users[city]
    paid = control * scale
    # Count noise in both the past window and the coming one
    s_now, s_paid = 1.96 * math.sqrt(2 * now), 1.96 * math.sqrt(control * scale**2 + paid)
    rows.append([city, now, s_now, now / (4 * DAYS), paid, s_paid, paid / (4 * DAYS)])
f = pd.DataFrame(rows, columns=["city", "now", "pm_now", "now_per_store", "paid", "pm_paid", "paid_per_store"])
print("\n   Forecast night orders, 23 November to 20 December 2026 (range = 95%, count noise only)")
for r in f.itertuples():
    print(f"   {r.city:10s} current offer {r.now:6,.0f} ± {r.pm_now:3.0f} ({r.now_per_store:4.1f} per store-night)   "
          f"fee for all {r.paid:6,.0f} ± {r.pm_paid:3.0f} ({r.paid_per_store:4.1f})")
print(f"   {'All cities':10s} current offer {f.now.sum():6,.0f} ± {np.hypot.reduce(f.pm_now):3.0f}"
      f"{'':25s}fee for all {f.paid.sum():6,.0f} ± {np.hypot.reduce(f.pm_paid):3.0f}")