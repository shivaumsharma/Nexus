import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from httpx import AsyncClient

ROOT = Path(__file__).resolve().parents[2]

# Runs against the seeded file in its own process: the app reads DATABASE_URL once, at import.
_PROBE = """
import json
from fastapi.testclient import TestClient
from nexus.api.main import app

with TestClient(app) as c:
    user = {"username": "visitor", "password": "password123"}
    role = c.post("/auth/register", json=user).json()["role"]
    token = c.post("/auth/login", data=user).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    node = {"id": "x", "name": "x", "node_type": "service", "metadata": {}}
    print(json.dumps({
        "role": role,
        "nodes": len(c.get("/graph/nodes", headers=h).json()),
        "edges": len(c.get("/graph/edges", headers=h).json()),
        "write": c.post("/graph/nodes", json=node, headers=h).status_code,
    }))
"""


async def test_home_redirects_to_the_demo(client: AsyncClient) -> None:
    response = await client.get("/")

    assert response.status_code == 307
    assert response.headers["location"] == "/demo"


def test_demo_is_seeded_before_visitors_arrive_and_they_can_only_read(tmp_path: Path) -> None:
    env = os.environ | {
        "DATABASE_URL": f"sqlite+aiosqlite:///{(tmp_path / 'demo.db').as_posix()}",
        "JWT_SECRET_KEY": "t" * 40,
        "PYTHONPATH": str(ROOT / "src"),
    }
    script = str(ROOT / "scripts" / "serve_demo.py")
    subprocess.run([sys.executable, script, "--seed-only"], env=env, check=True, timeout=60)
    out = subprocess.run(
        [sys.executable, "-c", _PROBE],
        env=env,
        check=True,
        timeout=60,
        capture_output=True,
        text=True,
    ).stdout

    assert json.loads(out) == {"role": "viewer", "nodes": 33, "edges": 52, "write": 403}


def test_public_demo_does_not_serve_metrics() -> None:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    script = str(ROOT / "scripts" / "serve_demo.py")
    server = subprocess.Popen([sys.executable, script], env=os.environ | {"PORT": str(port)})
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}") as visitor:
            deadline = time.monotonic() + 60
            while True:
                try:
                    assert visitor.get("/health").status_code == 200
                    break
                except httpx.TransportError:
                    assert server.poll() is None and time.monotonic() < deadline
                    time.sleep(0.2)
            assert visitor.get("/demo").status_code == 200
            assert visitor.get("/metrics").status_code == 404
    finally:
        server.terminate()
        server.wait(10)
