"""Writes the small files the dashboard reads. Run after answers.py."""
import os
import duckdb

con = duckdb.connect("zippto.duckdb")
os.makedirs("dashboard_data", exist_ok=True)

# Night store cost is spread over the orders of the same store and night
# (cost_sheet.json), so it stays correct under any dashboard filter.
con.sql("""
    COPY (
        WITH cost AS (
            SELECT night_store_cost_per_store_per_night_inr AS per_night
            FROM read_json('data/cost_sheet.json')
        ),
        base AS (
            SELECT m.*, CAST(created_ist AS DATE) AS order_date,
                   is_night AND is_since_launch AS charged
            FROM order_margin m
        )
        SELECT b.order_id, b.customer_id, b.store_id, b.city, b.order_date,
               CAST(hour(b.created_ist) AS INTEGER) AS hour,
               CAST(date_diff('day', DATE '2026-08-03', b.order_date) // 7 + 1 AS INTEGER) AS week,
               b.is_night, e.experiment_group,
               b.gmv, b.refund_amount, b.margin_before_store,
               b.delivered_minutes <= b.promised_minutes AS on_time,
               CASE WHEN b.charged
                    THEN c.per_night / count(*) OVER (PARTITION BY b.store_id, b.order_date, b.charged)
                    ELSE 0 END AS store_cost
        FROM base b
        CROSS JOIN cost c
        LEFT JOIN read_csv('data/experiment_assignment.csv') e USING (customer_id)
    ) TO 'dashboard_data/orders.parquet' (FORMAT parquet, COMPRESSION zstd)
""")
con.sql("""
    COPY (
        SELECT c.city, e.experiment_group, count(*) AS users
        FROM read_csv('data/experiment_assignment.csv') e
        JOIN read_csv('data/customers.csv') c USING (customer_id)
        GROUP BY ALL ORDER BY ALL
    ) TO 'dashboard_data/users.parquet' (FORMAT parquet)
""")

charged, expected = con.execute("""
    SELECT (SELECT sum(store_cost) FROM 'dashboard_data/orders.parquet'),
           (SELECT sum(store_cost) FROM night_store_cost)
""").fetchone()
print(f"Night store cost in dashboard: {charged:,.0f}, expected: {expected:,.0f}")
assert abs(charged - expected) < 1, "Store cost does not reconcile"
