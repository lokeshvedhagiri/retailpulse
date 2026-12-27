
from pathlib import Path

from pyspark.sql import SparkSession

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = (PROJECT_ROOT / "warehouse").resolve()

SOURCE_DIR = (
    PROJECT_ROOT
    / "data"
    / "gold"
    / "online_retail"
    / "star_schema"
)

TABLES = [
    "dim_product",
    "dim_customer",
    "dim_date",
    "dim_country",
    "fact_sales_line",
]

# Verify all source files before starting Spark.
for table in TABLES:
    source = SOURCE_DIR / f"{table}.parquet"

    if not source.exists():
        raise FileNotFoundError(f"Source not found: {source}")

spark = (
    SparkSession.builder
    .appName("RetailPulse-Star-Schema-Iceberg")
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
    print("\nCreating namespace...")
    spark.sql("""
        CREATE NAMESPACE IF NOT EXISTS retailpulse.analytics
    """)

    for table in TABLES:
        print(f"\nProcessing {table}...")

        source_path = SOURCE_DIR / f"{table}.parquet"

        df = spark.read.parquet(str(source_path))
        df.createOrReplaceTempView(f"{table}_source")

        spark.sql(f"""
            CREATE TABLE IF NOT EXISTS
            retailpulse.analytics.{table}
            USING iceberg
            AS SELECT * FROM {table}_source
        """)

        count = spark.sql(f"""
            SELECT COUNT(*) AS total
            FROM retailpulse.analytics.{table}
        """).first()["total"]

        print(f"{table}: {count:,} records")

    print("\nAll Star Schema Iceberg tables:")
    spark.sql("""
        SHOW TABLES IN retailpulse.analytics
    """).show(truncate=False)

    print("\nIceberg table snapshots:")
    for table in TABLES:
        print(f"\nSnapshots: {table}")

        spark.sql(f"""
            SELECT
                committed_at,
                snapshot_id,
                operation,
                summary['added-records'] AS added_records
            FROM retailpulse.analytics.{table}.snapshots
            ORDER BY committed_at
        """).show(truncate=False)

finally:
    spark.stop()
