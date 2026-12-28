WITH charges_by_account AS (
    SELECT account_id, SUM(amount) AS charged
    FROM charges GROUP BY account_id
), rebates_by_account AS (
    SELECT account_id, SUM(amount) AS rebated
    FROM rebates GROUP BY account_id
), per_account AS (
    SELECT a.id, COALESCE(c.charged, 0) AS charged, COALESCE(r.rebated, 0) AS rebated
    FROM accounts AS a
    LEFT JOIN charges_by_account AS c ON a.id = c.account_id
    LEFT JOIN rebates_by_account AS r ON a.id = r.account_id
    WHERE a.status = 'active'
)
SELECT COUNT(*) AS n_accounts, COALESCE(SUM(charged), 0) AS charged,
       COALESCE(SUM(rebated), 0) AS rebated,
       COALESCE(SUM(charged - rebated), 0) AS net
FROM per_account;
