import duckdb
import numpy as np

con = duckdb.connect("zippto.duckdb")

# If everyone paid the fee, assume all users behave like the control group
users = con.sql("""
    SELECT c.city, e.experiment_group AS grp, e.customer_id,
           count(o.order_id) AS orders,
           coalesce(sum(o.margin_before_store), 0) AS margin
    FROM read_csv('data/experiment_assignment.csv') e
    JOIN read_csv('data/customers.csv') c USING (customer_id)
    LEFT JOIN order_margin o ON o.customer_id = e.customer_id
                            AND o.is_since_launch AND o.is_night
    GROUP BY ALL
""").df()
store = con.sql("SELECT * FROM night_store_cost").df().set_index("city")

print("Night profit over 8 weeks if free delivery had never run (95% CI)")
tot = var = 0
for city, g in users.groupby("city"):
    c = g[g.grp == "control"]
    n, cost, sn = len(g), store.store_cost[city], store.store_nights[city]
    per_order = c.margin.sum() / c.orders.sum()
    profit = n * c.margin.mean() - cost
    se = n * c.margin.std() / np.sqrt(len(c))
    tot += profit; var += se**2
    print(f"{city:10s} now {g.margin.sum()-cost:+10,.0f} | fee charged {profit:+10,.0f} "
          f"[{profit-1.96*se:+,.0f}, {profit+1.96*se:+,.0f}] | orders/store-night "
          f"{g.orders.sum()/sn:.1f} -> {n*c.orders.mean()/sn:.1f} | margin/order {per_order:.2f} "
          f"| break-even {cost/sn/per_order:.1f}")
print(f"All cities  fee charged {tot:+,.0f} [{tot-1.96*var**.5:+,.0f}, {tot+1.96*var**.5:+,.0f}]")