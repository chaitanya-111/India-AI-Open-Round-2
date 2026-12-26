import duckdb

con = duckdb.connect("zippto.duckdb")

# Fixes 1 to 3: city names, duplicates, test orders
con.sql("""
    CREATE OR REPLACE TABLE clean_rows AS
    WITH cities AS (
        SELECT * EXCLUDE (city),
               CASE
                   WHEN lower(trim(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
                   WHEN lower(trim(city)) IN ('bombay', 'mumbai') THEN 'Mumbai'
                   WHEN lower(trim(city)) IN ('gurgaon', 'gurugram') THEN 'Gurugram'
                   WHEN lower(trim(city)) IN ('hyd', 'hyderabad') THEN 'Hyderabad'
               END AS city
        FROM orders_ist
    ),
    numbered AS (
        SELECT *,
               row_number() OVER (PARTITION BY order_id ORDER BY source_system) AS copy_no 
        FROM cities
    )
    SELECT * EXCLUDE (copy_no)
    FROM numbered
    WHERE copy_no = 1        
      AND NOT is_test     
""")

# Fix 4: attach each refund to its original order, keep delivered orders only
con.sql("""
    CREATE OR REPLACE TABLE clean_orders AS
    WITH refunds AS (
        SELECT replace(order_id, '-R', '') AS original_id,
               -sum(gmv) AS refund_amount
        FROM clean_rows
        WHERE status = 'REFUNDED'
        GROUP BY 1
    )
    SELECT o.*,
           coalesce(r.refund_amount, 0) AS refund_amount,
           hour(o.created_ist) < 4 AS is_night,          
           o.created_ist >= '2026-09-28' AS is_since_launch   
    FROM clean_rows o
    LEFT JOIN refunds r ON r.original_id = o.order_id
    WHERE o.status = 'DELIVERED'       
""")

def check(name, query):
    print(name, "->", con.execute(query).fetchone()[0])

check("Raw rows", "SELECT count(*) FROM raw_orders")
check("Rows after fixes 1 to 3", "SELECT count(*) FROM clean_rows")
check("Final delivered orders", "SELECT count(*) FROM clean_orders")
check("Cities (want 4)", "SELECT count(DISTINCT city) FROM clean_orders")
check("Missing city (want 0)", "SELECT count(*) FROM clean_rows WHERE city IS NULL")
check("Repeated IDs (want 0)", "SELECT count(*) - count(DISTINCT order_id) FROM clean_orders")
check("Refunds lost in the join (want 0)", """
    SELECT (SELECT count(*) FROM clean_rows WHERE status = 'REFUNDED')
         - (SELECT count(*) FROM clean_orders WHERE refund_amount > 0)
""")