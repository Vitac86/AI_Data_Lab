WITH sales AS (
    SELECT order_id, SUM(price) AS gross
    FROM tickets GROUP BY order_id
), returns_by_order AS (
    SELECT order_id, SUM(amount) AS refunded
    FROM refunds GROUP BY order_id
), per_order AS (
    SELECT o.id, COALESCE(s.gross, 0) AS gross, COALESCE(r.refunded, 0) AS refunded
    FROM orders AS o
    LEFT JOIN sales AS s ON o.id = s.order_id
    LEFT JOIN returns_by_order AS r ON o.id = r.order_id
    WHERE o.status = 'paid'
)
SELECT COUNT(*) AS n_orders, COALESCE(SUM(gross), 0) AS gross,
       COALESCE(SUM(refunded), 0) AS refunded,
       COALESCE(SUM(gross - refunded), 0) AS net
FROM per_order;
