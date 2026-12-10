import ast
from collections import defaultdict

from .values import compare


def parity(rows):
    return {
        "passed": sum(row["passed"] for row in rows), "total": len(rows),
        "rate": sum(row["passed"] for row in rows) / len(rows) if rows else None,
    }


def coverage_report(markers, observed, tests):
    if markers:
        exercised = sorted(set(markers).intersection(observed))
        return {
            "method": "Instrumented copy", "exercised": exercised,
            "total": len(markers), "rate": len(exercised) / len(markers),
            "uncovered": sorted(set(markers).difference(exercised)),
        }
    tags = sorted({case["branch"] for case in tests if case.get("branch")})
    return {"method": "No instrumentation", "exercised": [], "total": None,
            "rate": None, "uncovered": [], "test_purposes": tags}


class MutationSites(ast.NodeVisitor):
    REPLACEMENTS = {
        ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add, ast.FloorDiv: ast.Mod,
        ast.Div: ast.Mult, ast.Mod: ast.FloorDiv, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
        ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
        ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In,
        ast.And: ast.Or, ast.Or: ast.And,
    }

    def __init__(self):
        self.sites = []

    def generic_visit(self, node):
        for field in ("op", "ops"):
            current = getattr(node, field, None)
            if current is None:
                continue
            for index, operator in enumerate(current if isinstance(current, list) else [current]):
                replacement = self.REPLACEMENTS.get(type(operator))
                if replacement:
                    self.sites.append((node.lineno, node.col_offset, field, index, type(operator), replacement))
        super().generic_visit(node)


def mutate(code, limit=8):
    sites = MutationSites()
    sites.visit(ast.parse(code))
    for line, column, field, index, old, new in sites.sites[:limit]:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if (getattr(node, "lineno", None), getattr(node, "col_offset", None)) != (line, column):
                continue
            value = getattr(node, field, None)
            if isinstance(value, list) and index < len(value) and type(value[index]) is old:
                value[index] = new()
                break
            if type(value) is old:
                setattr(node, field, new())
                break
        yield {"line": line, "change": f"{old.__name__} → {new.__name__}", "code": ast.unparse(tree)}


def mutation_report(code, characterized, observe, ordered):
    mutants = []
    signatures = defaultdict(int)
    for mutant in mutate(code):
        killer = None
        for item in characterized:
            actual = observe(mutant["code"], item["args"])
            diff = compare(item["expected"], actual, ordered)
            if diff:
                killer = item["id"]
                break
        mutant.pop("code")
        mutant["status"] = "killed" if killer else "survived"
        mutant["killed_by"] = killer
        signatures[mutant["status"]] += 1
        mutants.append(mutant)
    return {
        "killed": signatures["killed"], "total": len(mutants), "mutants": mutants,
        "rate": signatures["killed"] / len(mutants) if mutants else None,
        "method": "Bounded operator mutation; equivalent mutations may survive",
    }
