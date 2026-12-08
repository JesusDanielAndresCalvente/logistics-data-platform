CREATE TABLE IF NOT EXISTS orders (
    order_id text PRIMARY KEY,
    warehouse text NOT NULL CHECK (warehouse IN ('MAD', 'BCN', 'VLC')),
    order_date date NOT NULL,
    promised_date date NOT NULL CHECK (promised_date >= order_date),
    units integer NOT NULL CHECK (units > 0)
);

CREATE TABLE IF NOT EXISTS shipments (
    order_id text PRIMARY KEY REFERENCES orders (order_id),
    carrier text NOT NULL CHECK (length(trim(carrier)) > 0),
    status text NOT NULL CHECK (status IN ('delivered', 'in_transit', 'exception')),
    delivered_date date,
    CHECK ((status = 'delivered') = (delivered_date IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS rejected_records (
    source_file text NOT NULL,
    record_number integer NOT NULL CHECK (record_number > 0),
    reason text NOT NULL,
    payload jsonb NOT NULL,
    PRIMARY KEY (source_file, record_number)
);
