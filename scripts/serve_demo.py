"""
serve_demo.py

Runs the BHEL demo as a public, throwaway site: builds a fresh SQLite
database, seeds it, and only then starts listening. Seeding first matters
because the first user to register becomes ADMIN, so the server must not
be reachable before that account exists. Its password and the JWT secret
are random for each start and are never stored or printed.

    python scripts/serve_demo.py      # PORT defaults to 8000
"""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SRC = SCRIPTS.parent / "src"


def seed_database() -> None:
    from fastapi.testclient import TestClient
    from seed_bhel_demo import seed_with

    from nexus.api.main import app

    with TestClient(app) as client:
        seed_with(client, "demo-admin", secrets.token_urlsafe(32))


def main() -> None:
    sys.path.insert(0, str(SRC))
    if sys.argv[1:] == ["--seed-only"]:
        seed_database()
        return

    db_path = Path(tempfile.mkdtemp(prefix="nexus-demo-")) / "demo.db"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_path.as_posix()}"
    os.environ["JWT_SECRET_KEY"] = secrets.token_urlsafe(32)
    os.environ["METRICS_ENABLED"] = "false"
    # A separate process, so its database connections never mix with the server's event loop.
    subprocess.run([sys.executable, __file__, "--seed-only"], check=True)

    import uvicorn

    uvicorn.run("nexus.api.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
