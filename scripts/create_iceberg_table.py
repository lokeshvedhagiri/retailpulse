
from pathlib import Path

from pyspark.sql import SparkSession

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = (PROJECT_ROOT / "warehouse").resolve()

SOURCE = (
    PROJECT_ROOT
    / "data"
    / "gold"
    / "online_retail"
    / "country_sales.parquet"
)

if not SOURCE.exists():
    raise FileNotFoundError(f"Gold source not found: {SOURCE}")

spark = (
    SparkSession.builder
    .appName("RetailPulse-Iceberg")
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
  
try:
    print("Reading Gold country sales...")
    df = spark.read.parquet(str(SOURCE))
    df.createOrReplaceTempView("country_sales_source")

    print("Creating namespace if it does not exist...")
    spark.sql("""
        CREATE NAMESPACE IF NOT EXISTS retailpulse.analytics
    """)

    print("Creating Iceberg table if it does not exist...")
    spark.sql("""
        CREATE TABLE IF NOT EXISTS retailpulse.analytics.country_sales
        USING iceberg
        AS SELECT * FROM country_sales_source
    """)

    print("\nCurrent table record count:")
    spark.sql("""
        SELECT COUNT(*) AS total_records
        FROM retailpulse.analytics.country_sales
    """).show()

    print("\nTop 10 countries:")
    spark.sql("""
        SELECT *
        FROM retailpulse.analytics.country_sales
        ORDER BY GrossSales DESC
        LIMIT 10
    """).show(truncate=False)

    print("\nSnapshots:")
    spark.sql("""
        SELECT
            committed_at,
            snapshot_id,
            parent_id,
            operation,
            summary['added-records'] AS added_records,
            summary['total-records'] AS total_records
        FROM retailpulse.analytics.country_sales.snapshots
        ORDER BY committed_at
    """).show(truncate=False)

    print("\nData files:")
    spark.sql("""
        SELECT
            file_path,
            file_format,
            record_count,
            file_size_in_bytes
        FROM retailpulse.analytics.country_sales.files
    """).show(truncate=False)

    print("\nTable history:")
    spark.sql("""
        SELECT *
        FROM retailpulse.analytics.country_sales.history
    """).show(truncate=False)

finally:
    spark.stop()
