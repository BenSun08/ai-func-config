"""Container health. Optional inference never gates review or existing records."""

import sys
from http.client import HTTPConnection
from tempfile import TemporaryFile


def check(kind):
    if kind == "api":
        client = HTTPConnection("127.0.0.1", 8000, timeout=4)
        try:
            client.request("GET", "/health/ready")
            return client.getresponse().status == 200
        finally:
            client.close()
    if kind != "worker":
        return False
    from busconfig.operations.config import DATA
    from busconfig.persistence.migrate import Database, check_current

    check_current(Database.from_env())
    with TemporaryFile(dir=DATA / "objects") as f:
        f.write(b"probe")
        f.flush()
    return True


if __name__ == "__main__":
    try:
        ok = check(*sys.argv[1:])
    except Exception:
        ok = False
    raise SystemExit(0 if ok else 1)
