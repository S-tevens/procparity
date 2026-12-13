"""Password gate for Gemini mode on a shared deployment.

Set GEMINI_MODE_PASSWORD to require it. Without it (local use) Gemini mode stays open.
The password travels in the X-Gemini-Password header, is compared in constant time and is
never logged. Repeated wrong guesses from one client are locked out for a while.
"""
import hashlib
import hmac
import os
import threading
import time

HEADER = "X-Gemini-Password"
MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


class Denied(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def required():
    return bool(os.getenv("GEMINI_MODE_PASSWORD", ""))


def _digest(value):
    return hashlib.sha256(value.encode("utf-8")).digest()


class Gate:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.failures = {}
        self.lock = threading.Lock()

    def _recent(self, client, now):
        times = [t for t in self.failures.get(client, []) if now - t < WINDOW_SECONDS]
        self.failures[client] = times
        return times

    def check(self, provided, client):
        """Raise Denied unless Gemini mode is open or the password matches."""
        expected = os.getenv("GEMINI_MODE_PASSWORD", "")
        if not expected:
            return
        now = self.clock()
        with self.lock:
            recent = self._recent(client, now)
            if len(recent) >= MAX_FAILURES:
                wait = int(WINDOW_SECONDS - (now - recent[0])) // 60 + 1
                raise Denied(429, f"Too many wrong Gemini passwords. Try again in {wait} min.")
        if provided and hmac.compare_digest(_digest(provided), _digest(expected)):
            with self.lock:
                self.failures.pop(client, None)
            return
        with self.lock:
            self._recent(client, now).append(now)
        if not provided:
            raise Denied(401, "Enter the Gemini password to use Gemini mode.")
        raise Denied(401, "The Gemini password is wrong.")


def client_id(request):
    """The caller's address. Behind Railway's proxy the last X-Forwarded-For hop is the real client."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"
