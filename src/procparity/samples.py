"""Authored fixtures and deterministic candidates for a credential-free demo."""
from .config import ROOT
from .contracts import TestInput

SAMPLES = ROOT / "samples"
SCHEMA = (SAMPLES / "schema.sql").read_text()
SEED = (SAMPLES / "seed.sql").read_text()

FIXTURES = {
    "half_cent_fee": {
        "name": "Half-cent fee", "tier": "easy", "ordered": False,
        "description": "A numeric fee exposes PostgreSQL's half-away-from-zero rounding.",
        "a": [(["0.10"], "Half-cent rounding"), (["0"], "Zero fee"),
              ([None], "NULL propagation"), (["-1"], "Negative amount error")],
        "b": [(["0.30"], "Different half-cent tie"), (["99999.90"], "Large amount")],
        "code": """def migrate(db, args):
    # SQL lines 3–5: return NULL for an absent amount.
    amount = args[0]
    if amount is None:
        return None
    # SQL lines 7–9: reject negative amounts.
    if amount < 0:
        fail("22023")
    # SQL line 11: round half a cent away from zero.
    return (amount * Decimal("0.05")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
""",
    },
    "account_balance": {
        "name": "Account balance", "tier": "easy", "ordered": False,
        "description": "A lookup preserves the distinction between a zero balance and a missing account.",
        "a": [([1], "Existing account"), ([3], "Zero balance"),
              ([99], "Unknown account"), ([None], "NULL identifier")],
        "b": [([2], "Second active account"), ([-1], "Negative identifier")],
        "code": """def migrate(db, args):
    rows = db.execute("SELECT balance FROM accounts WHERE id = %s", args)
    return rows[0][0] if rows else None
""",
    },
    "split_units": {
        "name": "Split units", "tier": "easy", "ordered": False,
        "description": "Signed integer division truncates toward zero and raises matching errors.",
        "a": [([7, 2], "Positive remainder"), ([-7, 2], "Negative remainder"),
              ([7, 0], "Division by zero"), ([None, 2], "NULL units")],
        "b": [([7, -2], "Negative divisor"), ([-2147483648, -1], "PostgreSQL integer overflow")],
        "code": """def migrate(db, args):
    units, buckets = args
    if units is None or buckets is None:
        return None
    if buckets == 0:
        fail("22012")
    result = abs(units) // abs(buckets)
    if (units < 0) != (buckets < 0):
        result = -result
    if result > 2147483647:
        fail("22003")
    return result
""",
    },
    "monthly_payments": {
        "name": "Monthly payments", "tier": "medium", "ordered": False,
        "description": "An aggregate is bounded by calendar dates, including leap day.",
        "a": [([1, "2024-02-01"], "Leap-month aggregation"), ([2, "2024-02-29"], "Empty month"),
              ([None, "2024-02-01"], "NULL account"), ([1, "2024-03-01"], "Next-month boundary")],
        "b": [([2, "2024-01-31"], "Month-end payment"), ([1, None], "NULL date")],
        "code": """def migrate(db, args):
    account, day = args
    if day is None or account is None:
        return None
    start = date(day.year, day.month, 1)
    end = date(day.year + (day.month == 12), day.month % 12 + 1, 1)
    rows = db.execute("SELECT coalesce(sum(amount), 0) FROM payments WHERE account_id = %s AND paid_on >= %s AND paid_on < %s", (account, start, end))
    return rows[0][0]
""",
    },
    "payment_bands": {
        "name": "Payment bands", "tier": "medium", "ordered": True,
        "description": "A cursor loop returns an ordered result set with a threshold boundary.",
        "a": [([1, "8"], "Exact threshold and mixed bands"), ([2, "0"], "All high"),
              ([1, None], "NULL threshold"), ([99, "8"], "Empty result")],
        "b": [([1, "3.75"], "Smallest payment at threshold"), ([1, "20"], "All standard")],
        "code": """def migrate(db, args):
    account, threshold = args
    rows = db.execute("SELECT id, amount FROM payments WHERE account_id = %s ORDER BY id", (account,))
    return [(key, "high" if threshold is not None and amount >= threshold else "standard") for key, amount in rows]
""",
    },
    "eligible_accounts": {
        "name": "Eligible accounts", "tier": "medium", "ordered": True,
        "description": "Three-valued SQL logic filters absent discounts and inactive accounts.",
        "a": [(["0"], "Exclude NULL and zero"), (["0.06"], "No matching account"),
              ([None], "Unknown threshold"), (["0.05"], "Threshold equality")],
        "b": [(["-0.01"], "Negative threshold"), (["0.03"], "Below stored discount")],
        "code": """def migrate(db, args):
    threshold = args[0]
    if threshold is None:
        return []
    rows = db.execute("SELECT id, discount, active FROM accounts ORDER BY id")
    return [(key, discount) for key, discount, active in rows if active and discount is not None and discount != 0 and discount >= threshold]
""",
    },
    "post_payment": {
        "name": "Post payment", "tier": "hard", "ordered": False,
        "description": "A PostgreSQL procedure updates account state and inserts a corresponding audit row.",
        "a": [([1, "2.50"], "Debit and audit write"), ([2, "20"], "Balance becomes zero"),
              ([3, "1"], "Inactive account rejected"), ([1, "0"], "Invalid amount error")],
        "b": [([2, "20.01"], "Insufficient funds"), ([1, None], "NULL amount error")],
        "code": """def migrate(db, args):
    account, amount = args
    if amount is None or amount <= 0:
        fail("22023")
    rows = db.execute("UPDATE accounts SET balance = balance - %s WHERE id = %s AND active AND balance >= %s RETURNING balance", (amount, account, amount))
    if not rows:
        fail("P0002")
    db.execute("INSERT INTO audit_log VALUES (%s, %s, %s)", (account, amount, "payment"))
    return rows
""",
    },
    "audit_count": {
        "name": "Audit event count", "tier": "hard", "ordered": False,
        "description": "Dynamic SQL is migrated to a parameterized query with a validated event filter.",
        "a": [([1, "payment"], "Matching event"), ([2, "refund"], "No matching events"),
              ([1, None], "NULL event rejected"), ([1, "other"], "Unknown event rejected")],
        "b": [([1, "refund"], "Second supported event"), ([None, "payment"], "NULL account")],
        "code": """def migrate(db, args):
    account, event = args
    if event not in ("payment", "refund"):
        fail("22023")
    rows = db.execute("SELECT count(*) FROM audit_log WHERE account_id = %s AND event = %s", (account, event))
    return rows[0][0]
""",
    },
    "average_discount": {
        "name": "Average discount", "tier": "medium", "ordered": False,
        "description": "avg() skips NULL discounts, so treating NULL as zero changes the answer.",
        "a": [(["0"], "NULL discount left out of the average"), (["150"], "No qualifying accounts"),
              ([None], "NULL minimum rejected"), (["50"], "Single account")],
        "b": [(["20"], "NULL discount at the boundary"), (["100"], "Balance equals the minimum")],
        "code": """def migrate(db, args):
    floor = args[0]
    if floor is None:
        fail("22004")
    rows = db.execute("SELECT discount FROM accounts WHERE balance >= %s", (floor,))
    # SQL avg() ignores NULLs rather than counting them as zero.
    values = [row[0] for row in rows if row[0] is not None]
    if not values:
        return 0
    return (sum(values) / len(values)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
""",
    },
    "days_overdue": {
        "name": "Days overdue", "tier": "medium", "ordered": False,
        "description": "Adding one month clamps 31 January to 29 February in a leap year; 30 days is not a month.",
        "a": [([1, "2024-03-01"], "Day after a leap-day grace end"), ([3, "2024-01-10"], "Within grace"),
              ([99, "2024-01-01"], "Unknown invoice"), ([1, None], "NULL date")],
        "b": [([3, "2024-01-16"], "Grace across a year end"), ([2, "2024-04-30"], "Last day of a 30-day month")],
        "code": """def migrate(db, args):
    invoice, as_of = args
    rows = db.execute("SELECT due_on FROM invoices WHERE id = %s", (invoice,))
    if not rows or as_of is None:
        return None
    due = rows[0][0]
    # One calendar month later, clamped to the last day of a shorter month.
    year = due.year + (due.month == 12)
    month = due.month % 12 + 1
    last = (date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)).day
    grace_end = date(year, month, min(due.day, last))
    if as_of <= grace_end:
        return 0
    return (as_of - grace_end).days
""",
    },
    "top_payments": {
        "name": "Top payments", "tier": "medium", "ordered": True,
        "description": "ORDER BY with equal amounts and a LIMIT needs the same tie-break to return the same rows.",
        "a": [([2, 2], "Tie on the largest amount"), ([1, 0], "Zero rows requested"),
              ([1, -1], "Negative limit rejected"), ([2, None], "NULL limit rejected")],
        "b": [([2, 3], "Tie at the cut-off"), ([99, 5], "Unknown account")],
        "code": """def migrate(db, args):
    account, max_rows = args
    if max_rows is None or max_rows < 0:
        fail("2201W")
    # Equal amounts are tie-broken by the lower payment id, as in the SQL.
    return db.execute("SELECT id, amount FROM payments WHERE account_id = %s ORDER BY amount DESC, id LIMIT %s", (account, max_rows))
""",
    },
    "apply_interest": {
        "name": "Apply interest", "tier": "hard", "ordered": False,
        "description": "A cursor loop credits interest row by row, rounding half-cent ties away from zero.",
        "a": [(["0.0006"], "Half-cent interest tie"), (["0"], "Zero rate credits nothing"),
              (["1.5"], "Rate above 1 rejected"), ([None], "NULL rate rejected")],
        "b": [(["0.003"], "Ties on both accounts"), (["0.05"], "Two accounts credited")],
        "code": """def migrate(db, args):
    rate = args[0]
    if rate is None or rate < 0 or rate > 1:
        fail("22023")
    touched = 0
    for key, balance in db.execute("SELECT id, balance FROM accounts WHERE active ORDER BY id"):
        interest = (balance * rate / 12).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if interest == 0:
            continue
        db.execute("UPDATE accounts SET balance = balance + %s WHERE id = %s", (interest, key))
        db.execute("INSERT INTO audit_log VALUES (%s, %s, %s)", (key, interest, "interest"))
        touched += 1
    return touched
""",
    },
    "transfer_funds": {
        "name": "Transfer funds", "tier": "hard", "ordered": False,
        "description": "An exception after the debit must roll the whole transfer back; NULL accounts never match.",
        "a": [([1, 2, "10"], "Move between active accounts"), ([1, 3, "10"], "Inactive target rolls back the debit"),
              ([1, 1, "5"], "Same account rejected"), ([1, 2, "0"], "Invalid amount")],
        "b": [([1, 99, "1"], "Unknown target rolls back"), ([None, None, "1"], "NULL accounts fall through to decline")],
        "code": """def migrate(db, args):
    source, target, amount = args
    if amount is None or amount <= 0:
        fail("22023")
    # NULL = NULL is not true in SQL, so only real equal ids are rejected here.
    if source is not None and source == target:
        fail("22023")
    if not db.execute("UPDATE accounts SET balance = balance - %s WHERE id = %s AND active AND balance >= %s RETURNING id", (amount, source, amount)):
        fail("P0002")
    credited = db.execute("UPDATE accounts SET balance = balance + %s WHERE id = %s AND active RETURNING id", (amount, target))
    if not credited:
        fail("P0002")
    db.execute("INSERT INTO audit_log VALUES (%s, %s, %s), (%s, %s, %s)", (source, -amount, "transfer", target, amount, "transfer"))
    return None
""",
    },
}


def catalog():
    return [
        {"id": key, **{field: item[field] for field in ("name", "tier", "description", "ordered")}}
        for key, item in FIXTURES.items()
    ]


def fixture(key):
    item = FIXTURES[key]
    return {
        "name": item["name"], "sample_id": key, "description": item["description"],
        "schema": SCHEMA, "seed": SEED,
        "source": (SAMPLES / "procedures" / f"{key}.sql").read_text(),
        "ordered": item["ordered"], "tests": [],
    }


def held_fixture(key, group):
    return [
        TestInput(args=args, purpose=purpose, branch="")
        for args, purpose in FIXTURES[key][group.lower()]
    ]


def authored_code(key, baseline):
    code = FIXTURES[key]["code"]
    if not baseline:
        return code
    substitutions = {
        "half_cent_fee": ("rounding=ROUND_HALF_UP", "rounding=ROUND_HALF_EVEN"),
        "split_units": ("result = -result", "result = units // buckets"),
        "monthly_payments": ("day.month % 12 + 1, 1", "day.month, 28"),
        "payment_bands": ("amount >= threshold", "amount > threshold"),
        "eligible_accounts": ("discount is not None and discount != 0 and discount >= threshold", "(discount or 0) >= threshold"),
        "post_payment": ('    db.execute("INSERT INTO audit_log VALUES (%s, %s, %s)", (account, amount, "payment"))\n', ""),
        "audit_count": ('event not in ("payment", "refund")', 'event is None'),
        "average_discount": ("[row[0] for row in rows if row[0] is not None]", "[row[0] or 0 for row in rows]"),
        "days_overdue": ("grace_end = date(year, month, min(due.day, last))", "grace_end = due + timedelta(days=30)"),
        "top_payments": ("ORDER BY amount DESC, id LIMIT", "ORDER BY amount DESC, id DESC LIMIT"),
        "apply_interest": ("rounding=ROUND_HALF_UP", "rounding=ROUND_HALF_EVEN"),
        "transfer_funds": ('    if not credited:\n        fail("P0002")\n', ""),
    }
    return code.replace(*substitutions[key]) if key in substitutions else code
