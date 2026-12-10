"""Standalone Python worker. Its only I/O capability is the query broker."""
import ast
import ctypes
import json
import re
import resource
import sys
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP, getcontext
from pathlib import Path

if __package__:
    from .values import pack, unpack
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from values import pack, unpack

MAX_MESSAGE = 2_000_000
ALLOWED = set("""
    Module FunctionDef arguments arg Return Assign AnnAssign AugAssign Expr Pass
    If IfExp For While Break Continue Try ExceptHandler Raise
    Constant Name Load Store Tuple List Set Dict Subscript Slice
    BinOp UnaryOp BoolOp Compare Call keyword Attribute
    Add Sub Mult Div FloorDiv Mod Pow UAdd USub Not And Or
    Eq NotEq Less LessEqual Lt LtE Gt GtE Is IsNot In NotIn
    ListComp DictComp SetComp GeneratorExp comprehension
    JoinedStr FormattedValue
""".split())
METHODS = set("""
    execute append extend insert pop count index sort reverse copy
    get items keys values setdefault update add discard
    lower upper strip lstrip rstrip startswith endswith split join replace find rfind
    quantize to_integral_value is_nan is_finite
    isoformat fromisoformat strftime strptime date time astimezone
    year month day hour minute second microsecond days seconds total_seconds
""".split())


class SqlError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def fail(code):
    if not isinstance(code, str) or not re.fullmatch(r"[0-9A-Z]{5}", code):
        raise ValueError("fail() expects a five-character PostgreSQL SQLSTATE")
    raise SqlError(code)


def validate(code):
    if len(code.encode()) > 50_000:
        raise ValueError("Candidate exceeds 50 KB")
    tree = ast.parse(code)
    definitions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    if (
        not definitions or len(definitions) != len(tree.body)
        or sum(node.name == "migrate" for node in definitions) != 1
    ):
        raise ValueError("Define migrate(db, args) and optional helper functions at module scope")
    entry = next(node for node in definitions if node.name == "migrate")
    if [arg.arg for arg in entry.args.args] != ["db", "args"]:
        raise ValueError("Use the signature migrate(db, args)")
    for node in ast.walk(tree):
        if type(node).__name__ not in ALLOWED:
            raise ValueError(f"Unsupported Python syntax: {type(node).__name__}")
        if isinstance(node, (ast.Name, ast.arg, ast.FunctionDef)):
            name = getattr(node, "id", getattr(node, "arg", getattr(node, "name", "")))
            if name.startswith("_"):
                raise ValueError("Private names are unavailable")
        if isinstance(node, ast.Attribute) and node.attr not in METHODS:
            raise ValueError(f"Unavailable attribute: {node.attr}")
        if isinstance(node, ast.FunctionDef) and (
            node.decorator_list or node.returns or node.args.defaults or node.args.kwonlyargs
            or node.args.posonlyargs or node.args.vararg or node.args.kwarg
        ):
            raise ValueError("Use plain functions without decorators, defaults, or return annotations")
    return tree


def send(message):
    line = json.dumps(message, allow_nan=False)
    if len(line) > MAX_MESSAGE:
        raise ValueError("Worker response exceeds the protocol limit")
    print(line, flush=True)


class Broker:
    def execute(self, query, params=()):
        send({"query": query, "params": pack(params)})
        line = sys.stdin.readline(MAX_MESSAGE + 1)
        response = json.loads(line)
        if "sqlstate" in response:
            raise SqlError(response["sqlstate"])
        if "error" in response:
            raise ValueError(response["error"])
        return unpack(response["rows"])


def restrict_process():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    if sys.platform != "linux":
        return
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    context = lib.seccomp_init(0x7FFF0000)
    if not context:
        raise RuntimeError("Could not initialize the worker syscall filter")
    try:
        for name in ("socket", "socketpair", "connect", "execve", "execveat", "fork", "vfork",
                     "clone", "clone3", "open", "openat", "openat2", "creat", "ptrace"):
            syscall = lib.seccomp_syscall_resolve_name(name.encode())
            if syscall >= 0 and lib.seccomp_rule_add(context, 0x00050001, syscall, 0) != 0:
                raise RuntimeError("Could not configure the worker syscall filter")
        if lib.seccomp_load(context) != 0:
            raise RuntimeError("Could not activate the worker syscall filter")
    finally:
        lib.seccomp_release(context)


def main():
    try:
        request = json.loads(sys.stdin.readline(MAX_MESSAGE + 1))
        tree = validate(request["code"])
        args = unpack(request["args"])
        program = compile(tree, "<candidate>", "exec")
        scope = {
            "__builtins__": {},
            "Decimal": Decimal, "ROUND_HALF_UP": ROUND_HALF_UP, "ROUND_HALF_EVEN": ROUND_HALF_EVEN,
            "date": date, "datetime": datetime, "time": time, "timedelta": timedelta, "timezone": timezone,
            "SqlError": SqlError, "fail": fail, "ValueError": ValueError, "TypeError": TypeError,
            "ArithmeticError": ArithmeticError, "ZeroDivisionError": ZeroDivisionError,
        }
        safe_functions = (
            abs, all, any, bool, dict, enumerate, float, int, len, list, max, min,
            range, reversed, round, set, sorted, str, sum, tuple, zip,
        )
        scope.update({function.__name__: function for function in safe_functions})
        # Load strptime's lazy dependencies before opening files is disabled.
        datetime.strptime("2000-01-01", "%Y-%m-%d")
        getcontext().prec = 4096
        restrict_process()
        exec(program, scope)
        send({"result": pack(scope["migrate"](Broker(), args))})
    except SqlError as exc:
        send({"sqlstate": exc.code})
    except Exception as exc:
        send({"error": f"{type(exc).__name__}: {str(exc)[:350]}"})


if __name__ == "__main__":
    main()
