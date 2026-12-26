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