from pathlib import Path
from pyspark.sql import SparkSession

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = (PROJECT_ROOT / "warehouse").resolve()

TABLE = "retailpulse.analytics.country_sales"

ORIGINAL_SNAPSHOT = 7793386656552502963
CURRENT_SNAPSHOT = 6107985222303383668

spark = (
    SparkSession.builder
    .appName("RetailPulse-Iceberg-TimeTravel")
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
    print("\n===== CURRENT TABLE =====")
    spark.sql(f"""
        SELECT COUNT(*) AS total_records
        FROM {TABLE}
    """).show()

    print("\n===== ORIGINAL SNAPSHOT: 38 RECORDS =====")
    spark.sql(f"""
        SELECT COUNT(*) AS total_records
        FROM {TABLE} VERSION AS OF {ORIGINAL_SNAPSHOT}
    """).show()

    print("\n===== CURRENT SNAPSHOT: 40 RECORDS =====")
    spark.sql(f"""
        SELECT COUNT(*) AS total_records
        FROM {TABLE} VERSION AS OF {CURRENT_SNAPSHOT}
    """).show()

    print("\n===== TEST RECORD IN ORIGINAL SNAPSHOT =====")
    spark.sql(f"""
        SELECT *
        FROM {TABLE} VERSION AS OF {ORIGINAL_SNAPSHOT}
        WHERE Country = 'RetailPulse_Test'
    """).show(truncate=False)

    print("\n===== TEST RECORD IN CURRENT SNAPSHOT =====")
    spark.sql(f"""
        SELECT *
        FROM {TABLE} VERSION AS OF {CURRENT_SNAPSHOT}
        WHERE Country = 'RetailPulse_Test'
    """).show(truncate=False)

finally:
    spark.stop()
