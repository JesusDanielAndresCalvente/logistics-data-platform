import os
import tempfile
import unittest
from collections import Counter
from json import JSONDecodeError
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pandas as pd
import psycopg
from psycopg import sql

from logistics.etl import extract, load, main, transform
from logistics.generate import generate


def fixture():
    with tempfile.TemporaryDirectory() as path:
        directory = Path(path)
        generate(directory)
        return extract(directory)


class ExtractTests(unittest.TestCase):
    def test_bad_file_aborts_before_connecting(self):
        cases = (
            ("orders.csv", "order_id\nORD-0001\n", ValueError, "must contain the order columns"),
            ("shipments.json", "[", JSONDecodeError, "Expecting value"),
        )
        for filename, contents, error, message in cases:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as path:
                directory = Path(path)
                generate(directory)
                (directory / filename).write_text(contents, encoding="utf-8")
                with patch("logistics.etl.DATA_DIR", directory), patch("psycopg.connect") as connect:
                    with self.assertRaisesRegex(error, message):
                        main()
                    connect.assert_not_called()


class TransformTests(unittest.TestCase):
    def test_seeded_data_and_rejects(self):
        raw_orders, raw_shipments = fixture()
        other_orders, other_shipments = fixture()
        pd.testing.assert_frame_equal(raw_orders, other_orders)
        pd.testing.assert_frame_equal(raw_shipments, other_shipments)

        orders, shipments, rejects = transform(raw_orders, raw_shipments)
        self.assertEqual((len(orders), len(shipments)), (1000, 999))
        self.assertEqual(Counter(row[2] for row in rejects), {
            "duplicate_order_id": 2, "invalid_units": 1,
            "invalid_delivery_date": 1, "unknown_order": 1,
        })
        self.assertTrue(orders.order_id.is_unique)
        self.assertTrue(shipments.order_id.is_unique)
        self.assertTrue(shipments.order_id.isin(orders.order_id).all())
        self.assertEqual(rejects[1][3].obj["units"], "0")

    def test_first_valid_record_wins(self):
        orders, shipments = fixture()
        orders.loc[0, "units"] = "0"
        orders.loc[1000, "warehouse"] = " mad "
        valid_orders, _, rejects = transform(orders, shipments)
        self.assertEqual(valid_orders.loc[1000, "warehouse"], "MAD")
        self.assertIn(("orders.csv", 1, "invalid_units"), [row[:3] for row in rejects])

    def test_units_respect_postgresql_integer_range(self):
        orders, shipments = fixture()
        orders.loc[1, "units"] = "2147483647"
        orders.loc[2, "units"] = "2147483648"
        valid_orders, _, rejects = transform(orders, shipments)
        self.assertEqual(valid_orders.loc[1, "units"], 2147483647)
        self.assertIn(("orders.csv", 3, "invalid_units"), [row[:3] for row in rejects])


@unittest.skipUnless(os.getenv("DATABASE_URL"), "requires PostgreSQL")
class LoadTests(unittest.TestCase):
    def test_rerun_and_failed_load_preserve_snapshot(self):
        orders, shipments, rejects = transform(*fixture())
        schema = sql.Identifier(f"test_{uuid4().hex}")
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
            with connection.transaction(force_rollback=True):
                connection.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
                connection.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
                queries = (
                    "SELECT * FROM orders ORDER BY order_id",
                    "SELECT * FROM shipments ORDER BY order_id",
                    "SELECT * FROM rejected_records ORDER BY source_file, record_number",
                )
                load(connection, orders, shipments, rejects)
                snapshot = [connection.execute(query).fetchall() for query in queries]
                self.assertEqual(tuple(map(len, snapshot)), (1000, 999, 5))

                load(connection, orders, shipments, rejects)
                self.assertEqual([connection.execute(query).fetchall() for query in queries], snapshot)

                invalid_shipments = shipments.assign(order_id="missing")
                with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                    load(connection, orders, invalid_shipments, rejects)
                self.assertEqual([connection.execute(query).fetchall() for query in queries], snapshot)
