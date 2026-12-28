WITH latest AS (
    SELECT order_id, MAX(step) AS step
    FROM events
    GROUP BY order_id
), debits AS (
    SELECT order_id, SUM(amount) AS total
    FROM entries
    WHERE kind = 'withdrawal' AND status = 'posted'
    GROUP BY order_id
), per_order AS (
    SELECT o.id, o.external_id, o.amount AS requested,
           COALESCE(d.total, 0) AS debited, e.state
    FROM orders o
    JOIN latest l ON l.order_id = o.id
    JOIN events e ON e.order_id = l.order_id AND e.step = l.step
    LEFT JOIN debits d ON d.order_id = o.id
    WHERE e.state <> 'cancelled'
)
SELECT COUNT(*) AS n_orders,
       COALESCE(SUM(requested), 0) AS requested,
       COALESCE(SUM(debited), 0) AS debited,
       COALESCE(SUM(requested - debited), 0) AS remaining
FROM per_order;
