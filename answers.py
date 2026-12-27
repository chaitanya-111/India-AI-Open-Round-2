import duckdb

con = duckdb.connect("zippto.duckdb")

def answer(title, query):
    print("\n" + title)
    con.sql(query).show(max_width=200)

answer("Q1. Delivered orders after cleaning (all 16 weeks)", """
    SELECT count(*) AS delivered_orders
    FROM clean_orders
""")

answer("Q2. Net GMV by city since launch", """
    SELECT city,
           round(sum(gmv) - sum(refund_amount), 2) AS net_gmv
    FROM clean_orders
    WHERE is_since_launch
    GROUP BY city
    ORDER BY net_gmv DESC
""")

answer("Q3. Night share of orders since launch (%)", """
    SELECT round(100.0 * count(*) FILTER (is_night) / count(*), 2) AS night_share_pct
    FROM clean_orders
    WHERE is_since_launch
""")

answer("Q4. Average order value since launch", """
    SELECT is_night,
           round(avg(gmv), 2) AS aov
    FROM clean_orders
    WHERE is_since_launch
    GROUP BY is_night
    ORDER BY is_night
""")

answer("Q5. On-time % since launch", """
    SELECT is_night,
           round(100.0 * count(*) FILTER (delivered_minutes <= promised_minutes) / count(*), 2) AS on_time_pct
    FROM clean_orders
    WHERE is_since_launch
    GROUP BY is_night
    ORDER BY is_night
""")

# ---------- Margin (Q6 and Q7) ----------
# Net revenue = 22% of (GMV - discount) + delivery fee   (cost_sheet.json)
# Order margin = net revenue - rider cost for that hour - packaging
con.sql("""
    CREATE OR REPLACE TABLE order_margin AS
    SELECT o.*,
           c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
           r.rider_cost_per_order AS rider_cost,
           c.packaging_cost_per_order AS packaging_cost,
           net_revenue - rider_cost - packaging_cost AS margin_before_store
    FROM clean_orders o
    JOIN read_csv('data/cost_rider_by_hour.csv') r ON r.hour = hour(o.created_ist)
    CROSS JOIN read_json('data/cost_sheet.json') c
""")

# Every night-enabled store is charged for every night since launch,
# whether or not it had orders
con.sql("""
    CREATE OR REPLACE TABLE night_store_cost AS
    SELECT s.city,
           count(*) AS store_nights,
           count(*) * any_value(c.night_store_cost_per_store_per_night_inr) AS store_cost
    FROM read_csv('data/stores.csv') s
    CROSS JOIN (SELECT DISTINCT CAST(created_ist AS DATE) AS night
                FROM clean_orders WHERE is_since_launch) n
    CROSS JOIN read_json('data/cost_sheet.json') c
    WHERE s.night_enabled
    GROUP BY s.city
""")

answer("Q6. Contribution margin per order since launch", """
    SELECT is_night,
           count(*) AS orders,
           round(avg(margin_before_store), 2) AS margin_before_store,
           round(CASE WHEN is_night
                      THEN (SELECT sum(store_cost) FROM night_store_cost) / count(*)
                      ELSE 0 END, 2) AS store_cost_per_order,
           round(avg(margin_before_store)
                 - CASE WHEN is_night
                        THEN (SELECT sum(store_cost) FROM night_store_cost) / count(*)
                        ELSE 0 END, 2) AS contribution_margin
    FROM order_margin
    WHERE is_since_launch
    GROUP BY is_night
    ORDER BY is_night
""")

answer("Q7. Contribution margin per night order by city", """
    SELECT m.city,
           count(*) AS night_orders,
           round(count(*) / any_value(s.store_nights), 1) AS orders_per_store_night,
           round(avg(m.margin_before_store) - any_value(s.store_cost) / count(*), 2) AS contribution_margin
    FROM order_margin m
    JOIN night_store_cost s ON s.city = m.city
    WHERE m.is_since_launch AND m.is_night
    GROUP BY m.city
    ORDER BY contribution_margin
""")

answer("Q8. Night repeat rate since launch (%)", """
    WITH per_customer AS (
        SELECT customer_id, count(*) AS night_orders
        FROM clean_orders
        WHERE is_since_launch AND is_night
        GROUP BY customer_id
    )
    SELECT count(*) AS night_customers,
           round(100.0 * count(*) FILTER (night_orders >= 2) / count(*), 2) AS repeat_rate_pct
    FROM per_customer
""")

answer("Q9. Refund rate since launch (% of GMV)", """
    SELECT is_night,
           round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct
    FROM clean_orders
    WHERE is_since_launch
    GROUP BY is_night
    ORDER BY is_night
""")

answer("Q10. Duplicate order rows removed", """
    SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows
    FROM raw_orders
""")

answer("Q11. Raw rows with UTC timestamps", """
    SELECT count(*) AS utc_rows
    FROM raw_orders
    WHERE created_at LIKE '%Z'
""")

answer("Q12. Night orders per assigned user, and lift", """
    WITH per_group AS (
        SELECT e.experiment_group,
               count(DISTINCT e.customer_id) AS users,
               count(o.order_id) AS night_orders
        FROM read_csv('data/experiment_assignment.csv') e
        LEFT JOIN clean_orders o
               ON o.customer_id = e.customer_id AND o.is_since_launch AND o.is_night
        GROUP BY e.experiment_group
    ),
    rates AS (
        SELECT max(night_orders / users) FILTER (experiment_group = 'free_delivery') AS free_delivery,
               max(night_orders / users) FILTER (experiment_group = 'control') AS control
        FROM per_group
    )
    SELECT round(free_delivery, 4) AS free_delivery,
           round(control, 4) AS control,
           round(100 * (free_delivery / control - 1), 2) AS lift_pct
    FROM rates
""")