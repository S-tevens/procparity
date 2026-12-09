"""Verify the credential-free judge path against a running ProcParity server."""
import argparse
import io
import json
import time
import zipfile
from hashlib import sha256
from urllib.request import Request, urlopen


def request(base, path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(base + path, data=body, headers={"Content-Type": "application/json"}), timeout=10) as response:
        return response.read()


def smoke(base):
    page = request(base, "/showcase")
    assert b"Run the rounding case" in page
    run = json.loads(request(base, "/api/runs", {
        "sample_id": "half_cent_fee", "mode": "demo", "mutations": False,
    }))
    path = f"/api/runs/{run['id']}"
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        record = json.loads(request(base, path))
        if record["state"] == "complete":
            break
        if record["state"] == "failed":
            raise RuntimeError(record["error"])
        time.sleep(0.5)
    else:
        raise TimeoutError("The showcase run did not finish.")
    result = record["result"]
    assert {case["group"] for case in result["tests"]} == {"A", "B"}
    assert all(case["passed"] for case in result["tests"])
    tie = next(case for case in result["baseline_tests"] if case["args"] == ["0.10"])
    assert tie["diff"]["result"] == {"expected": "0.01", "actual": "0.00"}
    request(base, path + "/review", {"action": "accept", "revision": result["revision"]})
    with zipfile.ZipFile(io.BytesIO(request(base, path + "/export"))) as archive:
        manifest = json.loads(archive.read("release.json"))
        assert manifest["revision"] == result["revision"]
        assert all(sha256(archive.read(name)).hexdigest() == digest for name, digest in manifest["sha256"].items())
    print("Showcase: observed rounding mismatch, verified both suites, accepted and checked bundle hashes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8501")
    smoke(parser.parse_args().url.rstrip("/"))
