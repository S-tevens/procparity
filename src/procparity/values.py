"""Lossless values across the process boundary and deterministic parity comparison."""
import base64
import json
import math
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID


def pack(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return {"t": "float", "v": repr(value)}
    if isinstance(value, (Decimal, UUID, bytes, datetime, date, time, timedelta)):
        if isinstance(value, bytes):
            encoded = base64.b64encode(value).decode()
        elif isinstance(value, timedelta):
            encoded = [value.days, value.seconds, value.microseconds]
        elif isinstance(value, (datetime, date, time)):
            encoded = value.isoformat()
        else:
            encoded = str(value)
        return {"t": type(value).__name__, "v": encoded}
    if isinstance(value, (list, tuple)):
        return {"t": "list", "v": [pack(item) for item in value]}
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return {"t": "dict", "v": {key: pack(item) for key, item in value.items()}}
    raise TypeError(f"Unsupported value type: {type(value).__name__}")


def unpack(value):
    if not isinstance(value, dict):
        return value
    kind, item = value["t"], value["v"]
    if kind == "list":
        return [unpack(element) for element in item]
    if kind == "dict":
        return {name: unpack(element) for name, element in item.items()}
    if kind == "bytes":
        return base64.b64decode(item)
    if kind == "timedelta":
        return timedelta(days=item[0], seconds=item[1], microseconds=item[2])
    return {
        "float": float,
        "Decimal": Decimal,
        "UUID": UUID,
        "datetime": datetime.fromisoformat,
        "date": date.fromisoformat,
        "time": time.fromisoformat,
    }[kind](item)


def present(value):
    if isinstance(value, dict):
        return {key: present(val) for key, val in value.items()}
    if isinstance(value, (tuple, list)):
        return [present(item) for item in value]
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (Decimal, UUID, bytes, timedelta)):
        return str(value)
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def numeric_key(value):
    number = Decimal(str(value))
    if not number.is_finite():
        return str(number)
    if not number:
        return "0"
    # normalize() applies the ambient Decimal precision.
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def canonical(value):
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, Decimal, float)):
        return {"number": numeric_key(value)}
    if isinstance(value, datetime) and value.tzinfo is not None:
        return pack(value.astimezone(timezone.utc))
    if isinstance(value, (list, tuple)):
        return [canonical(item) for item in value]
    if isinstance(value, dict):
        return {"object": {key: canonical(item) for key, item in sorted(value.items())}}
    return pack(value)


def sort_rows(rows):
    return sorted(rows, key=lambda row: json.dumps(canonical(row), sort_keys=True))


def compare(expected, actual, ordered):
    left, right = dict(expected), dict(actual)
    if not ordered and left["shape"] == "rows":
        if isinstance(left["result"], (tuple, list)):
            left["result"] = sort_rows(left["result"])
        if right["shape"] == "rows" and isinstance(right["result"], (tuple, list)):
            right["result"] = sort_rows(right["result"])
    return {
        field: {"expected": present(left[field]), "actual": present(right[field])}
        for field in ("shape", "result", "changes", "error")
        if canonical(left[field]) != canonical(right[field])
    }
