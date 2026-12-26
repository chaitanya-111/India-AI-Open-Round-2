import duckdb

con = duckdb.connect("zippto.duckdb")
con.sql("""
    CREATE OR REPLACE TABLE raw_orders AS
    SELECT * FROM read_csv('data/orders.csv', types={'created_at': 'VARCHAR'})
""")

def show(title, query):
    print("\n" + title)
    con.sql(query).show(max_rows=50)

cols = "order_id, city, created_at, source_system, status, gmv"

show("1. Rows and distinct IDs",
     "SELECT count(*) AS n, count(DISTINCT order_id) AS ids FROM raw_orders")
show("2. City spellings",
     "SELECT city, count(*) AS n FROM raw_orders GROUP BY city ORDER BY city")
show("3. Timestamps by source",
     "SELECT source_system, min(created_at), max(created_at), count(*) AS n FROM raw_orders GROUP BY 1")
show("4. Refund samples",
     f"SELECT {cols} FROM raw_orders WHERE status = 'REFUNDED' LIMIT 5")
show("5. Status and test flags",
     "SELECT status, is_test, count(*) AS n FROM raw_orders GROUP BY ALL ORDER BY ALL")
show("6. One repeated order ID", f"""
    SELECT {cols} FROM raw_orders WHERE order_id = (
        SELECT order_id FROM raw_orders GROUP BY order_id
        HAVING count(*) > 1 ORDER BY order_id LIMIT 1)
""")