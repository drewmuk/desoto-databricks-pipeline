from pyspark.sql.functions import (
    current_timestamp,
    input_file_name
)

# Define source and destination
landing_path = "/Volumes/desoto/bronze/landing/"

datasets = [
    "customers",
    "subscriptions",
    "usage_events",
    "invoices"
]

def ingest_bronze(dataset):

    source_path = f"{landing_path}{dataset}/*.csv"

    # Read source CSV files
    df = (
        spark.read
        .option("header", True)
        .option("inferSchema", False) # preserve initial data types
        .csv(source_path)
    )

    # Add ingestion metadata
    df = (
        df
        .withColumn("_ingested_at", current_timestamp())
        .withColumn("_source_file", input_file_name())
    )

    # Write to Delta table
    target_table = f"desoto.bronze.{dataset}"

    (
        df.write
        .format("delta")
        .mode("overwrite")
        .saveAsTable(target_table)
    )

    print(f"Successfully loaded {target_table}")
    print(f"Records: {df.count()}")


for dataset in datasets:
    ingest_bronze(dataset)
