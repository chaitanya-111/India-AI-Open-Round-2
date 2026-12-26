import duckdb

con = duckdb.connect("zippto.duckdb")

con.sql("""
    CREATE OR REPLACE VIEW orders_ist AS
    SELECT *,
           CASE WHEN created_at LIKE '%Z'
                THEN CAST(replace(replace(created_at, 'T', ' '), 'Z', '') AS TIMESTAMP)
                     + INTERVAL 330 MINUTE
                ELSE CAST(created_at AS TIMESTAMP)
           END AS created_ist
    FROM raw_orders
""")

print("\nC. Different orders that share the same IST second")
con.sql("""
    SELECT count(*) AS shared_seconds, sum(ids) AS orders_involved
    FROM (SELECT created_ist, count(DISTINCT order_id) AS ids
          FROM orders_ist GROUP BY created_ist HAVING count(DISTINCT order_id) > 1)
""").show()

print("\nD. Five refunds next to their original orders")
con.sql("""
    SELECT DISTINCT r.order_id AS refund_id, o.order_id AS original_id,
           o.created_ist AS ordered_at, r.created_ist AS refunded_at,
           o.gmv AS order_gmv, r.gmv AS refund_gmv
    FROM orders_ist r
    JOIN orders_ist o ON o.order_id = replace(r.order_id, '-R', '')
    WHERE r.status = 'REFUNDED'
      AND o.created_ist >= '2026-09-28' AND hour(o.created_ist) < 4
    ORDER BY refund_id
    LIMIT 5
""").show(max_width=200)