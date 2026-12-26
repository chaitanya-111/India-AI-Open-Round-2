import math
import duckdb
import numpy as np

con = duckdb.connect("zippto.duckdb")

# One row per ASSIGNED customer, including those who never ordered at night
users = con.sql("""
    SELECT e.customer_id, e.experiment_group AS grp, c.city,
           count(o.order_id) FILTER (NOT o.is_since_launch)              AS pre_orders,
           count(o.order_id) FILTER (o.is_since_launch AND o.is_night)   AS night_orders,
           count(o.order_id) FILTER (o.is_since_launch AND NOT o.is_night) AS day_orders,
           coalesce(sum(o.gmv) FILTER (o.is_since_launch AND o.is_night), 0) AS night_gmv,
           coalesce(sum(o.margin_before_store) FILTER (o.is_since_launch AND o.is_night), 0) AS night_margin
    FROM read_csv('data/experiment_assignment.csv') e
    JOIN read_csv('data/customers.csv') c USING (customer_id)
    LEFT JOIN order_margin o USING (customer_id)
    GROUP BY ALL
""").df()
T, C = users[users.grp == "free_delivery"], users[users.grp == "control"]

def p_value(z):
    return math.erfc(abs(z) / math.sqrt(2))

def compare(name, t, c):
    """Difference in means with a 95% CI; lift CI uses the delta method."""
    t, c = np.asarray(t, float), np.asarray(c, float)
    mt, mc = t.mean(), c.mean()
    vt, vc = t.var(ddof=1) / len(t), c.var(ddof=1) / len(c)
    d, se = mt - mc, math.sqrt(vt + vc)
    lift, lse = mt / mc - 1, math.sqrt(vt / mc**2 + vc * mt**2 / mc**4)
    print(f"{name:32s} free {mt:8.4f}  control {mc:8.4f}  diff {d:+.4f} "
          f"[{d-1.96*se:+.4f}, {d+1.96*se:+.4f}]  lift {100*lift:+.1f}% "
          f"[{100*(lift-1.96*lse):+.1f}%, {100*(lift+1.96*lse):+.1f}%]  p={p_value(d/se):.2g}")

print("\n1. Randomisation")
n = len(users)
z = (len(T) - n / 2) / math.sqrt(n / 4)
print(f"Group sizes: free {len(T)}, control {len(C)}, p={p_value(z):.2f} for a 50/50 split")
compare("Orders per user before launch", T.pre_orders, C.pre_orders)
for city in sorted(users.city.unique()):
    compare(f"Share of users in {city}", T.city == city, C.city == city)

print("\n2. Effect per assigned user")
compare("Night orders (Q12)", T.night_orders, C.night_orders)
compare("Conversion (1+ night order)", T.night_orders > 0, C.night_orders > 0)
compare("Night margin before store cost", T.night_margin, C.night_margin)
compare("Day orders", T.day_orders, C.day_orders)

print("\n3. Among night buyers only (descriptive: not a randomised comparison)")
TB, CB = T[T.night_orders > 0], C[C.night_orders > 0]
compare("Night orders per buyer", TB.night_orders, CB.night_orders)

def aov(g):  # ratio metric, standard error clustered by customer
    r = g.night_gmv.sum() / g.night_orders.sum()
    resid = g.night_gmv - r * g.night_orders
    return r, resid.std() / math.sqrt(len(g)) / g.night_orders.mean()
(rt, st), (rc, sc) = aov(TB), aov(CB)
d, se = rt - rc, math.hypot(st, sc)
print(f"AOV: free {rt:.2f}, control {rc:.2f}, diff {d:+.2f} "
      f"[{d-1.96*se:+.2f}, {d+1.96*se:+.2f}], p={p_value(d/se):.2g}")

print("\n4. Novelty check: night orders per assigned user, by week")
weekly = con.sql("""
    SELECT customer_id,
           date_diff('day', DATE '2026-09-28', CAST(created_ist AS DATE)) // 7 + 1 AS week,
           count(*) AS n
    FROM clean_orders WHERE is_since_launch AND is_night GROUP BY ALL
""").df().pivot(index="customer_id", columns="week", values="n")
weekly = weekly.reindex(users.customer_id).fillna(0)
is_t = (users.grp == "free_delivery").to_numpy()
for w in weekly.columns:
    compare(f"Week {w}", weekly[w].to_numpy()[is_t], weekly[w].to_numpy()[~is_t])