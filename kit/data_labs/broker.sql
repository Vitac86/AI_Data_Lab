-- Учебная имитация сверки вывода денег в QORT. Все записи вымышлены.
-- Снимок полный. Каждое поручение имеет хотя бы один статус.
-- Внутри поручения большее значение step означает более поздний статус.
-- Суммы в целых рублях. Налог в запрошенную сумму не входит.
PRAGMA foreign_keys = ON;
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    external_id TEXT NOT NULL UNIQUE,
    amount INTEGER NOT NULL CHECK (amount > 0)
);
CREATE TABLE events (
    order_id INTEGER NOT NULL REFERENCES orders(id),
    step INTEGER NOT NULL CHECK (step > 0),
    state TEXT NOT NULL CHECK (state IN ('accepted', 'processing', 'executed', 'cancelled')),
    PRIMARY KEY (order_id, step)
);
CREATE TABLE entries (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    kind TEXT NOT NULL CHECK (kind IN ('withdrawal', 'tax')),
    status TEXT NOT NULL CHECK (status IN ('posted', 'pending', 'void')),
    amount INTEGER NOT NULL CHECK (amount > 0)
);

INSERT INTO orders VALUES
    (1, 'LK-1042', 10000), (2, 'LK-1043', 4000), (3, 'LK-1044', 5000),
    (4, 'LK-1045', 8000), (5, 'LK-1046', 4000);

INSERT INTO events VALUES
    (1, 1, 'accepted'), (1, 2, 'processing'),
    (2, 1, 'accepted'), (2, 2, 'executed'),
    (3, 1, 'accepted'),
    (4, 1, 'accepted'), (4, 2, 'cancelled'),
    (5, 1, 'accepted');

INSERT INTO entries VALUES
    (11, 1, 'withdrawal', 'posted', 3000),
    (12, 1, 'withdrawal', 'posted', 3000),
    (21, 2, 'withdrawal', 'posted', 4000),
    (22, 2, 'tax', 'posted', 500),
    (41, 4, 'withdrawal', 'void', 8000),
    (51, 5, 'withdrawal', 'pending', 4000);
