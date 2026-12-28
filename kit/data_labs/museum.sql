-- Fictional museum. Each ticket is a separate line item. Use order status to identify paid orders.
-- Currency amounts are integer roubles. "paid" includes fully refunded orders.
PRAGMA foreign_keys = ON;
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('paid', 'cancelled'))
);
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    price INTEGER NOT NULL CHECK (price >= 0)
);
CREATE TABLE refunds (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    amount INTEGER NOT NULL CHECK (amount > 0)
);
INSERT INTO orders VALUES (1,'paid'), (2,'paid'), (3,'paid'), (4,'paid'), (5,'cancelled');
INSERT INTO tickets VALUES
(11,1,1200), (12,1,1200),
(21,2,1600),
(31,3,2100), (32,3,1900),
(41,4,500),
(51,5,10000);
INSERT INTO refunds VALUES (111,1,300), (112,1,300), (311,3,400), (411,4,500);
