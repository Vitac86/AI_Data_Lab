-- Deliberately suspect query. Find a counterexample before replacing it.
SELECT COUNT(DISTINCT o.id) AS n_orders, SUM(t.price) AS gross,
       SUM(COALESCE(r.amount, 0)) AS refunded,
       SUM(t.price) - SUM(COALESCE(r.amount, 0)) AS net
FROM orders AS o
JOIN tickets AS t ON o.id = t.order_id
LEFT JOIN refunds AS r ON o.id = r.order_id
WHERE o.status = 'paid';
