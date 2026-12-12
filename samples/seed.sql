INSERT INTO accounts (id, balance, discount, active) VALUES
    (1, 100.00, 0.05, true), (2, 20.00, NULL, true), (3, 0.00, 0, false);
INSERT INTO payments (id, account_id, amount, paid_on) VALUES
    (1, 1, 16.25, '2024-02-01'), (2, 1, 3.75, '2024-02-29'),
    (3, 1, 8, '2024-03-01'), (4, 2, 1.25, '2024-01-31'),
    (5, 2, 1.25, '2024-03-15'), (6, 2, 5.00, '2024-03-20'), (7, 2, 5.00, '2024-03-21');
INSERT INTO audit_log (account_id, amount, event) VALUES (1, 5, 'payment'), (1, 2, 'refund'), (2, 1, 'payment');
INSERT INTO invoices (id, account_id, due_on, amount) VALUES
    (1, 1, '2024-01-31', 50.00), (2, 2, '2024-03-31', 10.00), (3, 1, '2023-12-15', 5.00);
