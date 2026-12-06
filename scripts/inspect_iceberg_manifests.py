from pathlib import Path
from pyspark.sql import SparkSession

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = (ROOT / "warehouse").resolve()

spark = (
    SparkSession.builder
    .appName("RetailPulse-Manifest-Inspection")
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
    print("\n===== MANIFEST TABLE SCHEMA =====")
    spark.sql("""
        DESCRIBE TABLE retailpulse.analytics.country_sales.manifests
    """).show(truncate=False)

    print("\n===== CURRENT TABLE MANIFESTS =====")
    spark.sql("""
        SELECT
            content,
            path,
            length,
            added_snapshot_id,
            added_data_files_count,
            existing_data_files_count,
            deleted_data_files_count
        FROM retailpulse.analytics.country_sales.manifests
    """).show(truncate=False)

    print("\n===== ENTRIES TABLE SCHEMA =====")
    spark.sql("""
        DESCRIBE TABLE retailpulse.analytics.country_sales.entries
    """).show(truncate=False)


    print("\n===== INDIVIDUAL DATA FILE ENTRIES =====")
    spark.sql("""
        SELECT
            status,
            snapshot_id,
            data_file.file_path AS file_path,
            data_file.record_count AS record_count,
            data_file.file_size_in_bytes AS file_size
        FROM retailpulse.analytics.country_sales.entries
        ORDER BY snapshot_id
    """).show(truncate=False)


finally:
    spark.stop()


