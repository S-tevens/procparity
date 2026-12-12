"""Plain-English reasons for a parity difference, derived from the observed values alone.

Each explanation names the most likely cause in migration terms (rounding, NULL logic, row
order, a missing write, a rolled-back change) so a reviewer can act without decoding JSON.
They are heuristics over evidence that is shown next to them, never a substitute for it.
"""
from decimal import Decimal, InvalidOperation

SQLSTATES = {
    "22012": "division by zero", "22003": "a numeric value out of range", "22023": "an invalid parameter value",
    "22004": "a NULL value that is not allowed", "2201W": "an invalid row limit", "P0002": "no matching row",
    "23505": "a duplicate key", "23503": "a missing referenced row", "23502": "a NULL in a required column",
    "22P02": "text that is not a valid value of its type", "22008": "a date or time out of range",
}


def error_name(code):
    if code is None:
        return "no error"
    if code == "python-error":
        return "an unhandled Python exception"
    return f"SQLSTATE {code} ({SQLSTATES[code]})" if code in SQLSTATES else f"SQLSTATE {code}"


def number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def explain_result(expected, actual):
    if expected is None and actual is not None:
        return "PostgreSQL returned NULL here and Python returned a value. Check how NULL inputs or missing rows propagate."
    if actual is None and expected is not None:
        return "Python returned None where PostgreSQL returned a value. A NULL check or empty-result branch is too broad."
    left, right = number(expected), number(actual)
    if left is not None and right is not None:
        gap = abs(left - right)
        places = max(-left.as_tuple().exponent, -right.as_tuple().exponent, 0)
        if places and gap == Decimal(1).scaleb(-places):
            return (f"The values differ by one unit in the last decimal place ({gap}). This is the signature of a rounding "
                    "mode difference: PostgreSQL round() takes ties away from zero, while Python's default is half-to-even.")
        if left == -right:
            return "The sign differs. Check negative-number handling, for example integer division truncating toward zero."
        if places == 0 and gap == 1 and (left < 0 or right < 0):
            return ("Off by one on a negative result. PostgreSQL integer division truncates toward zero, while Python's // "
                    "rounds down, so the two disagree whenever exactly one operand is negative.")
        if places == 0 and gap and gap <= 31:
            return (f"Off by {gap}. Check date arithmetic (adding a month is not adding 30 days, and month ends and leap "
                    "days clamp) or an inclusive versus exclusive range boundary.")
        return f"Numeric results differ ({expected} vs {actual}). Compare the arithmetic and any filters feeding it."
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return (f"PostgreSQL returned {len(expected)} row(s) and Python {len(actual)}. A filter, limit or "
                    "NULL comparison selects a different set of rows.")
        if sorted(map(repr, expected)) == sorted(map(repr, actual)):
            return ("The same rows come back in a different order. The SQL ordering, including its tie-break on equal "
                    "values, was not reproduced.")
        changed = sum(left != right for left, right in zip(expected, actual))
        return (f"Same number of rows, but {changed} of {len(expected)} differ. A per-row condition (often >= versus >), a "
                "computed column, or the tie-break deciding which equal rows are kept was translated differently.")
    if isinstance(expected, str) and isinstance(actual, str):
        return "Text or date values differ. Check calendar arithmetic (month ends, leap days) and string formatting."
    return "The returned value differs from PostgreSQL's."


def explain_changes(expected, actual):
    expected, actual = expected or {}, actual or {}
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    if missing:
        return f"PostgreSQL changed {', '.join(missing)} but Python left it unchanged. A write was dropped in translation."
    if extra:
        return (f"Python changed {', '.join(extra)} where PostgreSQL left it untouched. A write happened on a path "
                "where the SQL raises or skips, so nothing should persist.")
    tables = sorted(table for table in expected if expected[table] != actual.get(table))
    return f"Both changed {', '.join(tables) or 'the same tables'}, but the resulting rows differ. Compare the written values."


def explain(diff):
    """One sentence per differing field, ordered by what a reviewer should look at first."""
    reasons = []
    if "error" in diff:
        expected, actual = diff["error"]["expected"], diff["error"]["actual"]
        if expected and not actual:
            reasons.append(f"PostgreSQL raised {error_name(expected)} and Python did not. A guard clause is missing or too narrow.")
        elif actual and not expected:
            reasons.append(f"Python raised {error_name(actual)} on an input PostgreSQL accepts. A guard clause is too broad.")
        else:
            reasons.append(f"Both failed, with different errors: PostgreSQL {error_name(expected)}, Python {error_name(actual)}.")
    if "changes" in diff:
        reasons.append(explain_changes(diff["changes"]["expected"], diff["changes"]["actual"]))
    if "result" in diff and "error" not in diff:
        reasons.append(explain_result(diff["result"]["expected"], diff["result"]["actual"]))
    if "shape" in diff:
        reasons.append("The kind of result differs (a single value, rows or nothing). Match the routine's return type.")
    return reasons
