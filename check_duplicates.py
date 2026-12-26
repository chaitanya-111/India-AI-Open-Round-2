import duckdb

con = duckdb.connect("zippto.duckdb")

print("\nA. Across all repeated order IDs, how many disagree on each column?")
con.sql("""
    WITH ist AS (
        SELECT *,
               CASE WHEN created_at LIKE '%Z'
                    THEN CAST(replace(replace(created_at, 'T', ' '), 'Z', '') AS TIMESTAMP)
                         + INTERVAL 330 MINUTE
                    ELSE CAST(created_at AS TIMESTAMP)
               END AS created_ist
        FROM raw_orders
    ),
    repeated AS (
        SELECT order_id,
               count(DISTINCT source_system) AS sources,
               count(DISTINCT city)          AS cities,
               count(DISTINCT created_at)    AS raw_times,
               count(DISTINCT created_ist)   AS ist_times,
               count(DISTINCT customer_id)   AS customers,
               count(DISTINCT gmv)           AS gmvs,
               count(DISTINCT status)        AS statuses
        FROM ist
        GROUP BY order_id
        HAVING count(*) > 1
    )
    SELECT count(*)                          AS repeated_ids,
           count(*) FILTER (sources > 1)     AS diff_source,
           count(*) FILTER (cities > 1)      AS diff_city,
           count(*) FILTER (raw_times > 1)   AS diff_raw_time,
           count(*) FILTER (ist_times > 1)   AS diff_ist_time,
           count(*) FILTER (customers > 1)   AS diff_customer,
           count(*) FILTER (gmvs > 1)        AS diff_gmv,
           count(*) FILTER (statuses > 1)    AS diff_status
    FROM repeated
""").show(max_width=200)

print("\nB. Rows that SELECT DISTINCT * would remove")
con.sql("""
    SELECT (SELECT count(*) FROM raw_orders)
         - (SELECT count(*) FROM (SELECT DISTINCT * FROM raw_orders)) AS removed
""").show()