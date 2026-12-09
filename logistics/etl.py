import csv
import json
import logging
import os
from pathlib import Path

import pandas as pd
import psycopg
from psycopg.types.json import Jsonb

from logistics.generate import DATA_DIR, ORDER_COLUMNS, SHIPMENT_COLUMNS

SCHEMA = Path(__file__).resolve().parents[1] / "sql" / "schema.sql"
MAX_UNITS = 2_147_483_647
LOG = logging.getLogger(__name__)


def extract(directory):
    with (directory / "orders.csv").open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file, strict=True)
        header = next(reader, [])
        if sorted(header) != sorted(ORDER_COLUMNS):
            raise ValueError("orders.csv must contain the order columns")
        rows = list(reader)
        if any(len(row) != len(header) for row in rows):
            raise ValueError("orders.csv contains a row with an unexpected number of fields")
    orders = pd.DataFrame(rows, columns=header)

    shipments = json.loads((directory / "shipments.json").read_text(encoding="utf-8"))
    if not isinstance(shipments, list) or any(
        not isinstance(row, dict) or set(row) != set(SHIPMENT_COLUMNS)
        or any(value is not None and not isinstance(value, str) for value in row.values())
        for row in shipments
    ):
        raise ValueError("shipments.json must be an array of shipment objects with text or null values")
    return orders[list(ORDER_COLUMNS)], pd.DataFrame(shipments, columns=SHIPMENT_COLUMNS)


def parse_date(values):
    iso_dates = values.where(values.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", na=False))
    return pd.to_datetime(iso_dates, format="%Y-%m-%d", errors="coerce")


def split_rows(raw, clean, source, rules):
    reasons = pd.Series("", index=raw.index)
    for reason, invalid in rules:
        reasons.loc[reasons.eq("") & invalid] = reason

    # Deduplicate after validation so an invalid row cannot hide a valid one.
    valid = reasons.eq("")
    duplicates = clean.loc[valid, "order_id"].duplicated()
    reasons.loc[duplicates.index[duplicates]] = "duplicate_order_id"
    rejected = [
        (source, index + 1, reasons.at[index], Jsonb(raw.loc[index].to_dict()))
        for index in raw.index[reasons.ne("")]
    ]
    return clean.loc[reasons.eq("")], rejected


def transform(orders, shipments):
    clean_orders = orders.astype("string").apply(lambda column: column.str.strip())
    clean_orders["warehouse"] = clean_orders["warehouse"].str.upper()
    for column in ("order_date", "promised_date"):
        clean_orders[column] = parse_date(clean_orders[column])
    units = clean_orders["units"]
    clean_orders["units"] = pd.to_numeric(
        units.where(units.str.fullmatch(r"[0-9]{1,10}", na=False)), errors="coerce"
    )
    clean_orders, order_rejects = split_rows(orders, clean_orders, "orders.csv", [
        ("invalid_order_id", ~clean_orders["order_id"].str.fullmatch(r"ORD-[0-9]{4,}", na=False)),
        ("unknown_warehouse", ~clean_orders["warehouse"].isin(["MAD", "BCN", "VLC"])),
        ("invalid_order_dates", clean_orders["order_date"].isna()
         | clean_orders["promised_date"].isna()
         | clean_orders["promised_date"].lt(clean_orders["order_date"])),
        ("invalid_units", clean_orders["units"].isna()
         | clean_orders["units"].le(0) | clean_orders["units"].gt(MAX_UNITS)),
    ])

    clean_shipments = shipments.astype("string").apply(lambda column: column.str.strip())
    clean_shipments["status"] = clean_shipments["status"].str.lower()
    delivery = clean_shipments["delivered_date"]
    clean_shipments["delivered_date"] = parse_date(delivery)
    order_date = clean_shipments["order_id"].map(clean_orders.set_index("order_id")["order_date"])
    delivered = clean_shipments["status"].eq("delivered").fillna(False)
    missing_delivery = delivery.isna() | delivery.eq("").fillna(False)
    delivery_date = clean_shipments["delivered_date"]
    clean_shipments, shipment_rejects = split_rows(shipments, clean_shipments, "shipments.json", [
        ("unknown_order", order_date.isna()),
        ("invalid_carrier", clean_shipments["carrier"].isna() | clean_shipments["carrier"].eq("")),
        ("invalid_status", ~clean_shipments["status"].isin(["delivered", "in_transit", "exception"])),
        ("invalid_delivery_date", (delivered & (delivery_date.isna() | delivery_date.lt(order_date)))
         | (~delivered & ~missing_delivery)),
    ])
    return clean_orders, clean_shipments, order_rejects + shipment_rejects


def load(connection, orders, shipments, rejects):
    # Replace the snapshot and its rejects together so a failed insert restores both.
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute(SCHEMA.read_text(encoding="utf-8"))
        cursor.execute("TRUNCATE orders, shipments, rejected_records")
        cursor.executemany(
            "INSERT INTO orders (order_id, warehouse, order_date, promised_date, units) "
            "VALUES (%s, %s, %s, %s, %s)",
            [(key, warehouse, ordered.date(), promised.date(), int(units))
             for key, warehouse, ordered, promised, units in orders.itertuples(index=False, name=None)],
        )
        cursor.executemany(
            "INSERT INTO shipments (order_id, carrier, status, delivered_date) VALUES (%s, %s, %s, %s)",
            [(key, carrier, status, date.date() if pd.notna(date) else None)
             for key, carrier, status, date in shipments.itertuples(index=False, name=None)],
        )
        cursor.executemany(
            "INSERT INTO rejected_records (source_file, record_number, reason, payload) VALUES (%s, %s, %s, %s)",
            rejects,
        )


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raw_orders, raw_shipments = extract(DATA_DIR)
    LOG.info("Read %d orders and %d shipments", len(raw_orders), len(raw_shipments))
    orders, shipments, rejects = transform(raw_orders, raw_shipments)
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        load(connection, orders, shipments, rejects)
    LOG.info("Loaded %d orders and %d shipments; rejected %d records", len(orders), len(shipments), len(rejects))


if __name__ == "__main__":
    main()
