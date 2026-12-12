"""Boundary inputs derived from parameter types alone.

No model sees or chooses these. They join the kept-back set, so a translation can never be
tuned to them, and a routine with inputs always has kept-back tests even when every
model-written case duplicates one used while writing.
"""
from .contracts import TestInput

# Values that commonly expose translation bugs: zero, signs, rounding ties, type limits,
# empty strings, leap days and month ends. NULL is added for every parameter.
EDGES = {
    "smallint": [0, -1, 32767, -32768],
    "integer": [0, -1, 2147483647, -2147483648],
    "bigint": [0, -1, 9223372036854775807, -9223372036854775808],
    "numeric": ["0", "0.005", "0.015", "-0.01", "99999999.995"],
    "real": [0, -1.5, 1e-07],
    "double precision": [0, -1.5, 1e-15],
    "text": ["", " ", "Ünïcode"],
    "character varying": ["", " ", "Ünïcode"],
    "boolean": [True, False],
    "date": ["2024-02-29", "2024-01-31", "2023-12-31"],
    "timestamp without time zone": ["2024-02-29T23:59:59", "2024-01-01T00:00:00"],
    "timestamp with time zone": ["2024-02-29T23:59:59+00:00", "2024-03-10T02:30:00-05:00"],
}
TYPICAL = {
    "smallint": 1, "integer": 1, "bigint": 1, "numeric": "1.25", "real": 1.5, "double precision": 1.5,
    "text": "payment", "character varying": "payment", "boolean": True, "date": "2024-02-01",
    "timestamp without time zone": "2024-02-01T12:00:00", "timestamp with time zone": "2024-02-01T12:00:00+00:00",
}
LIMIT = 6


def describe(value):
    if value is None:
        return "NULL"
    if isinstance(value, str):
        return f'"{value}"' if value.strip() else ("empty text" if not value else "a single space")
    return str(value)


def boundary_inputs(params, known=lambda kind: [], limit=LIMIT):
    """Vary one input at a time from a typical call, round-robin across inputs.

    `known(kind)` returns values of that type found in the starting data, so the typical call
    tends to reach the routine's main path (an existing account rather than a missing one).
    """
    inputs = [param for param in params if param["mode"] in ("i", "b")]
    if not inputs or any(param["type"] not in EDGES for param in inputs):
        return []
    base = []
    for param in inputs:
        found = [value for value in known(param["type"]) if value is not None]
        base.append(found[0] if found else TYPICAL[param["type"]])
    variants = [[None, *EDGES[param["type"]]] for param in inputs]
    cases = []
    for depth in range(max(map(len, variants))):
        for position, param in enumerate(inputs):
            if depth >= len(variants[position]):
                continue
            args = list(base)
            args[position] = variants[position][depth]
            others = ", others typical" if len(inputs) > 1 else ""
            cases.append(TestInput(
                args=args, purpose=f"Generated boundary: {param['name']} = {describe(args[position])}{others}",
                branch="generated",
            ))
    # Spread the limit across inputs instead of exhausting the first one.
    return cases[: limit * 3]
