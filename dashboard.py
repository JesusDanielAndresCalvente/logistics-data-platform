import os
from pathlib import Path

import pandas as pd
import psycopg
import streamlit as st


def load_reports():
    sql = Path(__file__).with_name("sql") / "analytics.sql"
    reports = []
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as connection:
        connection.read_only = True
        with connection.cursor() as cursor:
            cursor.execute(sql.read_text(encoding="utf-8"))
            while True:
                reports.append(pd.DataFrame(
                    cursor.fetchall(), columns=[column.name for column in cursor.description]
                ))
                if cursor.nextset() is None:
                    return reports


def main():
    st.set_page_config(page_title="Logistics Performance", layout="wide")
    st.title("Logistics Performance")
    st.caption("Synthetic orders · Latest loaded snapshot")
    st.button("Refresh data")

    try:
        workload, delivery, carriers, rejects = load_reports()
    except psycopg.errors.UndefinedTable:
        st.info("Load a batch into PostgreSQL to see the dashboard.")
        return
    except psycopg.OperationalError:
        st.error("Could not connect to PostgreSQL. Check that the database is running and refresh.")
        return

    delivered = int(delivery["delivered"].sum())
    late = int(delivery["late"].sum())
    # Use total deliveries as the denominator so each shipment has equal weight.
    late_rate = f"{100 * late / delivered:.2f}%" if delivered else "—"
    orders_metric, shipments_metric, late_metric, rejects_metric = st.columns(4)
    orders_metric.metric("Orders", f"{int(workload['orders'].sum()):,}")
    shipments_metric.metric("Accepted shipments", f"{int(carriers['shipments'].sum()):,}")
    late_metric.metric("Late deliveries", late_rate, help="Late deliveries as a share of delivered shipments.")
    rejects_metric.metric("Rejected records", f"{int(rejects['rejected'].sum()):,}")

    st.divider()
    performance, volume = st.columns([3, 2])
    with performance:
        st.subheader("Delivery punctuality")
        warehouse = st.selectbox("Delivery warehouse", ["All warehouses", *workload["warehouse"]])
        selected = delivery if warehouse == "All warehouses" else delivery[delivery["warehouse"] == warehouse]
        if selected.empty:
            st.info("No completed deliveries for this selection.")
        else:
            st.bar_chart(
                selected.assign(late_pct=selected["late_pct"].astype(float)),
                x="warehouse", y="late_pct", x_label="Warehouse", y_label="Late deliveries (%)",
                color="#087e75", height=250,
            )
            st.dataframe(selected, hide_index=True, column_config={
                "warehouse": "Warehouse", "delivered": "Delivered", "late": "Late",
                "late_pct": "Late (%)", "avg_delivery_days": "Average days",
            })

    with volume:
        st.subheader("Warehouse workload")
        if workload.empty:
            st.info("No accepted orders in the current snapshot.")
        else:
            st.bar_chart(
                workload, x="warehouse", y="orders", x_label="Warehouse", y_label="Orders",
                color="#315b77", height=250,
            )
            st.dataframe(workload, hide_index=True, column_config={
                "warehouse": "Warehouse", "orders": "Orders", "units": "Units",
            })

    carrier_panel, quality_panel = st.columns(2)
    with carrier_panel:
        st.subheader("Carrier exceptions")
        st.dataframe(carriers, hide_index=True, column_config={
            "carrier": "Carrier", "shipments": "Shipments", "exceptions": "Exceptions",
            "exception_pct": "Exceptions (%)",
        })
    with quality_panel:
        st.subheader("Data quality")
        st.dataframe(rejects, hide_index=True, column_config={
            "source_file": "Source file", "reason": "Reason", "rejected": "Rejected",
        })


if __name__ == "__main__":
    main()
