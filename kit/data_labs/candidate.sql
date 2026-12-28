-- Сомнительный отчёт. Найдите контрпример в журналах.
SELECT COUNT(DISTINCT o.id) AS n_orders,
       SUM(o.amount) AS requested,
       COALESCE(SUM(p.amount), 0) AS debited,
       SUM(o.amount) - COALESCE(SUM(p.amount), 0) AS remaining
FROM orders o
JOIN events e ON e.order_id = o.id
LEFT JOIN entries p ON p.order_id = o.id
    AND p.kind = 'withdrawal' AND p.status = 'posted'
WHERE e.state <> 'cancelled';
