-- Fictional broker, one reporting month. Status is observed at month-end.
-- Fees and rebates are separate account entries in whole roubles.
-- A rebate can relate to a fee from a prior month.
PRAGMA foreign_keys = ON;
CREATE TABLE accounts (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('active', 'closed'))
);
CREATE TABLE charges (
    id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    amount INTEGER NOT NULL CHECK (amount > 0)
);
CREATE TABLE rebates (
    id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    amount INTEGER NOT NULL CHECK (amount > 0)
);
INSERT INTO accounts VALUES (1,'active'), (2,'active'), (3,'active'), (4,'active'), (5,'closed');
INSERT INTO charges VALUES
(11,1,1200), (12,1,1200),
(21,2,1600),
(31,3,2100), (32,3,1900),
(41,4,500),
(51,5,10000);
INSERT INTO rebates VALUES (111,1,300), (112,1,300), (311,3,400), (411,4,500);
