"""Replay exported comparisons on a freshly isolated PostgreSQL fixture."""
import argparse
import json
from pathlib import Path

from .contracts import TestInput
from .database import Database
from .pipeline import characterize, compare_suite, make_case
from .execution import validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="Directory containing the unzipped export")
    args = parser.parse_args()
    folder = args.bundle
    code = (folder / "migration.py").read_text()
    validate(code)
    metadata = json.loads((folder / "metadata.json").read_text())
    tests = json.loads((folder / "tests.json").read_text())
    with Database(
        (folder / "schema.sql").read_text(), (folder / "seed.sql").read_text(),
        (folder / "procedure.sql").read_text(), metadata["routine"]["ordered"],
    ) as db:
        cases = [
            make_case(TestInput(args=test["args"], purpose=test["purpose"], branch=test["branch"]),
                      db.routine, test["group"], int(test["id"][1:]))
            for test in tests
        ]
        rows = compare_suite(db, code, characterize(db, cases))
    print(json.dumps(rows, indent=2))
    return int(any(not row["passed"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
