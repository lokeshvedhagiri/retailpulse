
from pathlib import Path
from pyspark.sql import SparkSession

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = (ROOT / "warehouse").resolve()

spark = (
    SparkSession.builder
    .appName("RetailPulse-Schema-Evolution")
    .master("local[2]")
    .config(
        "spark.jars.packages",
        "org.apache.iceberg:iceberg-spark-runtime-4.1_2.13:1.12.0",
    )
    .config(
        "spark.sql.extensions",
        "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
    )
    .config(
        "spark.sql.catalog.retailpulse",
        "org.apache.iceberg.spark.SparkCatalog",
    )
    .config(
        "spark.sql.catalog.retailpulse.type",
        "hadoop",
    )
    .config(
        "spark.sql.catalog.retailpulse.warehouse",
        WAREHOUSE.as_uri(),
    )
    .getOrCreate()
)

TABLE = "retailpulse.analytics.country_sales_schema_lab"
SOURCE = "retailpulse.analytics.country_sales"

try:
    # 1. Create an isolated learning table
    spark.sql("""
        CREATE TABLE IF NOT EXISTS retailpulse.analytics.country_sales_schema_lab
        USING iceberg
        AS SELECT * FROM retailpulse.analytics.country_sales
    """)

    print("\n===== ORIGINAL LEARNING TABLE =====")
    spark.sql(f"DESCRIBE TABLE {TABLE}").show(truncate=False)

    before_count = spark.sql(
        f"SELECT COUNT(*) AS total FROM {TABLE}"
    ).first()["total"]

    print(f"Records before schema change: {before_count}")

    # 2. Add a new column without rewriting existing records
    spark.sql(f"""
        ALTER TABLE {TABLE}
        ADD COLUMN SalesChannel STRING
    """)

    print("\n===== UPDATED TABLE SCHEMA =====")
    spark.sql(f"DESCRIBE TABLE {TABLE}").show(truncate=False)

    # 3. Verify existing records
    after_count = spark.sql(
        f"SELECT COUNT(*) AS total FROM {TABLE}"
    ).first()["total"]

    null_count = spark.sql(f"""
        SELECT COUNT(*) AS total
        FROM {TABLE}
        WHERE SalesChannel IS NULL
    """).first()["total"]

    print("\n===== VALIDATION =====")
    print(f"Records before change: {before_count}")
    print(f"Records after change:  {after_count}")
    print(f"NULL SalesChannel values: {null_count}")

    # 4. Inspect snapshots
    print("\n===== SNAPSHOT HISTORY =====")
    spark.sql(f"""
        SELECT *
        FROM {TABLE}.snapshots
        ORDER BY committed_at
    """).show(truncate=False)

finally:
    spark.stop()
