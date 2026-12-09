import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

DATA_DIR = Path("data")
ORDER_COLUMNS = ("order_id", "warehouse", "order_date", "promised_date", "units")
SHIPMENT_COLUMNS = ("order_id", "carrier", "status", "delivered_date")


def generate(directory):
    rng = random.Random(42)
    start = date(2026, 1, 1)
    orders = []
    shipments = []
    for number in range(1, 1001):
        order_id = f"ORD-{number:04d}"
        ordered = start + timedelta(days=rng.randrange(30))
        promised = ordered + timedelta(days=3)
        status = rng.choice(("delivered", "delivered", "delivered", "in_transit", "exception"))
        delivered = ordered + timedelta(days=rng.randint(1, 6)) if status == "delivered" else None
        orders.append(dict(zip(ORDER_COLUMNS, (
            order_id, rng.choice(("MAD", "BCN", "VLC")), str(ordered),
            str(promised), rng.randint(1, 30),
        ))))
        shipments.append(dict(zip(SHIPMENT_COLUMNS, (
            order_id, rng.choice(("Iberia Freight", "Atlas Parcel", "Ruta Express")),
            status, str(delivered) if delivered else None,
        ))))

    # Seed rejects so every run exercises duplicates, invalid units and missing delivery data.
    orders.extend([orders[0].copy(), {**orders[1], "order_id": "ORD-1001", "units": 0}])
    shipments.extend([
        shipments[0].copy(),
        {**shipments[1], "order_id": "ORD-1001"},
    ])
    shipments[2].update(status="delivered", delivered_date=None)

    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "orders.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=ORDER_COLUMNS)
        writer.writeheader()
        writer.writerows(orders)
    (directory / "shipments.json").write_text(json.dumps(shipments, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    generate(DATA_DIR)
    print(f"Generated orders.csv and shipments.json in {DATA_DIR}")
