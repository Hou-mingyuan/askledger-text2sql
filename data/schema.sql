-- AskLedger schema: synthetic finance & supply-chain data.
-- All rows are generated; no real company or personal data.

CREATE TABLE suppliers (
    supplier_id   INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    country       TEXT NOT NULL,
    category      TEXT NOT NULL,          -- e.g. electronics, packaging, logistics
    payment_terms_days INTEGER NOT NULL DEFAULT 30,
    created_at    TEXT NOT NULL           -- ISO date
);

CREATE TABLE purchase_orders (
    po_id         INTEGER PRIMARY KEY,
    supplier_id   INTEGER NOT NULL REFERENCES suppliers(supplier_id),
    order_date    TEXT NOT NULL,          -- ISO date
    expected_date TEXT NOT NULL,
    received_date TEXT,                   -- NULL until goods arrive
    status        TEXT NOT NULL CHECK (status IN
                    ('open', 'partially_received', 'received', 'cancelled')),
    currency      TEXT NOT NULL DEFAULT 'USD',
    total_amount  REAL NOT NULL
);

CREATE TABLE invoices (
    invoice_id    INTEGER PRIMARY KEY,
    po_id         INTEGER REFERENCES purchase_orders(po_id),
    supplier_id   INTEGER NOT NULL REFERENCES suppliers(supplier_id),
    issue_date    TEXT NOT NULL,
    due_date      TEXT NOT NULL,
    amount        REAL NOT NULL,
    currency      TEXT NOT NULL DEFAULT 'USD',
    status        TEXT NOT NULL CHECK (status IN
                    ('unpaid', 'partially_paid', 'paid', 'overdue', 'disputed'))
);

CREATE TABLE payments (
    payment_id    INTEGER PRIMARY KEY,
    invoice_id    INTEGER NOT NULL REFERENCES invoices(invoice_id),
    payment_date  TEXT NOT NULL,
    amount        REAL NOT NULL,
    method        TEXT NOT NULL CHECK (method IN
                    ('bank_transfer', 'card', 'wire', 'check'))
);

CREATE TABLE inventory (
    sku           TEXT PRIMARY KEY,
    product_name  TEXT NOT NULL,
    category      TEXT NOT NULL,
    warehouse     TEXT NOT NULL,
    quantity_on_hand INTEGER NOT NULL,
    reorder_level INTEGER NOT NULL,
    unit_cost     REAL NOT NULL,
    last_restocked TEXT                   -- ISO date
);
