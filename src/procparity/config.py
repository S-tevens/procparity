import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def bounded_int(name, default, minimum, maximum):
    value = int(os.getenv(name, default))
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://procparity:procparity@127.0.0.1:5432/procparity"
)
RUN_DB = Path(os.getenv("RUN_DB", ROOT / "var" / "runs.sqlite"))
SANDBOX_TIMEOUT = bounded_int("SANDBOX_TIMEOUT_SECONDS", 10, 1, 60)
MODEL_TIMEOUT = bounded_int("GEMINI_TIMEOUT_SECONDS", 60, 5, 180)
REPAIR_LIMIT = bounded_int("REPAIR_MAX_ATTEMPTS", 3, 0, 5)
