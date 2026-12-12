CREATE TABLE accounts (
    id integer PRIMARY KEY,
    balance numeric NOT NULL,
    discount numeric,
    active boolean NOT NULL
);
CREATE TABLE audit_log (
    account_id integer NOT NULL REFERENCES accounts(id),
    amount numeric NOT NULL,
    event text NOT NULL
);
CREATE TABLE payments (
    id integer PRIMARY KEY,
    account_id integer NOT NULL REFERENCES accounts(id),
    amount numeric NOT NULL,
    paid_on date NOT NULL
);
CREATE TABLE invoices (
    id integer PRIMARY KEY,
    account_id integer NOT NULL REFERENCES accounts(id),
    due_on date NOT NULL,
    amount numeric NOT NULL
);
