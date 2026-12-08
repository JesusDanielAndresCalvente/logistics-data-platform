-- Warehouse workload, including orders without a valid shipment.
SELECT warehouse, count(*) AS orders, sum(units) AS units
FROM orders
GROUP BY warehouse
ORDER BY orders DESC, warehouse;

-- Delivery performance. The late rate uses delivered shipments only.
SELECT o.warehouse,
       count(*) AS delivered,
       count(*) FILTER (WHERE s.delivered_date > o.promised_date) AS late,
       round(100.0 * count(*) FILTER (WHERE s.delivered_date > o.promised_date) / count(*), 2)
           AS late_pct,
       round(avg(s.delivered_date - o.order_date), 2) AS avg_delivery_days
FROM shipments s
JOIN orders o USING (order_id)
WHERE s.status = 'delivered'
GROUP BY o.warehouse
ORDER BY o.warehouse;

-- Share of accepted shipments currently in exception, by carrier.
SELECT carrier, count(*) AS shipments,
       count(*) FILTER (WHERE status = 'exception') AS exceptions,
       round(100.0 * count(*) FILTER (WHERE status = 'exception') / count(*), 2) AS exception_pct
FROM shipments
GROUP BY carrier
ORDER BY exception_pct DESC, carrier;

SELECT source_file, reason, count(*) AS rejected
FROM rejected_records
GROUP BY source_file, reason
ORDER BY source_file, reason;
