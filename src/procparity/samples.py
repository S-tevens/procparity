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
    }
    return code.replace(*substitutions[key]) if key in substitutions else code
