-- Deliberately suspect query. Find a counterexample before replacing it.
SELECT COUNT(DISTINCT a.id) AS n_accounts, SUM(c.amount) AS charged,
       SUM(COALESCE(r.amount, 0)) AS rebated,
       SUM(c.amount) - SUM(COALESCE(r.amount, 0)) AS net
FROM accounts AS a
JOIN charges AS c ON a.id = c.account_id
LEFT JOIN rebates AS r ON a.id = r.account_id
WHERE a.status = 'active';
