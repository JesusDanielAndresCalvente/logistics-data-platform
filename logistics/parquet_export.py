import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import psycopg
from pyspark.sql import SparkSession, functions as F


OUTPUT_DIR = Path("data/parquet")
ORDER_SCHEMA = "order_id string, warehouse string, order_date date, promised_date date, units int"
SHIPMENT_SCHEMA = "order_id string, carrier string, status string, delivered_date date"


def read_snapshot(database_url):
    with psycopg.connect(database_url) as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        # Keep the ETL from truncating the source tables during export.
        connection.execute("LOCK TABLE orders, shipments IN ACCESS SHARE MODE")
        orders = connection.execute(
            "SELECT order_id, warehouse, order_date, promised_date, units FROM orders"
        ).fetchall()
        shipments = connection.execute(
            "SELECT order_id, carrier, status, delivered_date FROM shipments"
        ).fetchall()
    return orders, shipments


def delivery_performance(orders, shipments):
    return (
        orders.join(shipments.where(F.col("status") == "delivered"), "order_id")
        .groupBy("warehouse")
        .agg(
            F.count("*").alias("delivered"),
            F.count(F.when(F.col("delivered_date") > F.col("promised_date"), 1)).alias("late"),
            F.round(F.avg(F.datediff("delivered_date", "order_date")), 2).alias("avg_delivery_days"),
        )
        .withColumn("late_pct", F.round(F.col("late") * 100.0 / F.col("delivered"), 2))
        .select("warehouse", "delivered", "late", "late_pct", "avg_delivery_days")
        .orderBy("warehouse")
    )


def export_snapshot(spark, orders, shipments, output_directory):
    output_directory.mkdir(parents=True, exist_ok=True)
    target = output_directory / f"snapshot-{uuid4().hex}"
    with TemporaryDirectory(prefix=".staging-", dir=output_directory) as work:
        staged = Path(work) / "snapshot"
        order_path = str(staged / "orders")
        shipment_path = str(staged / "shipments")
        spark.createDataFrame(orders, ORDER_SCHEMA).write.parquet(order_path)
        spark.createDataFrame(shipments, SHIPMENT_SCHEMA).write.parquet(shipment_path)
        metrics = delivery_performance(spark.read.parquet(order_path), spark.read.parquet(shipment_path))
        metrics.write.parquet(str(staged / "delivery_performance"))
        # Expose the snapshot directory only after all three writes succeed.
        staged.rename(target)
    return target


def main():
    orders, shipments = read_snapshot(os.environ["DATABASE_URL"])
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("logistics-parquet")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    try:
        snapshot = export_snapshot(spark, orders, shipments, OUTPUT_DIR)
        print(f"Exported {len(orders)} orders and {len(shipments)} shipments to {snapshot}", flush=True)
        spark.read.parquet(str(snapshot / "delivery_performance")).orderBy("warehouse").show()
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
