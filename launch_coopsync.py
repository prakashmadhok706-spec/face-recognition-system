"""Windows service startup and readiness checks for start_coopsync.bat."""
import http.client
import json
import msvcrt
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time


APP = Path(__file__).resolve().parent / "CoopSyncAI"
PORTAL = "http://localhost:5173/"


def ready(host, port, path):
    connection = http.client.HTTPConnection(host, port, timeout=2)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        body = response.read(65536)
        if response.status != 200:
            raise RuntimeError(f"Port {port} returned HTTP {response.status} for {path}.")
        if path == "/":
            if b"<title>CoopSync AI" not in body or b"/src/main.tsx" not in body:
                raise RuntimeError(f"Port {port} is occupied by a different web application.")
        else:
            info = json.loads(body)
            if not isinstance(info, dict) or info.get("service") != "CoopSync AI ERP Ecosystem":
                raise RuntimeError(f"Port {port} did not return the CoopSync API.")
            return info.get("status") == "healthy" and info.get("database") == "connected"
        return True
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def wait_ready(host, port, path, process=None):
    # A monotonic deadline works even when cmd.exe has no interactive input.
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if ready(host, port, path):
            return
        if process is not None and process.poll() is not None:
            break
        time.sleep(1)
    raise RuntimeError(f"{host}:{port}{path} did not become ready. Check the server window.")


def ensure(name, host, port, path, command):
    try:
        with socket.create_connection((host, port), timeout=0.5):
            pass
    except OSError:
        folder = APP / name
        if name == "frontend" and not (folder / "node_modules").is_dir():
            subprocess.run(["npm.cmd", "install"], cwd=folder, check=True)
        print(f"Starting {name} on port {port}...")
        process = subprocess.Popen(command, cwd=folder, creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        print(f"Checking existing server on port {port} for reuse...")
        process = None
    wait_ready(host, port, path, process)
    print(f"[OK] CoopSync {name} ready on port {port}.")


def main():
    # Windows releases this lock when the launcher exits, even after a crash.
    with (Path(tempfile.gettempdir()) / "coopsync-start.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError("Another CoopSync launch is in progress.") from None
        ensure("backend", "127.0.0.1", 8000, "/api/health",
               [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
                "--port", "8000", "--reload"])
        ensure("frontend", "localhost", 5173, "/",
               ["cmd.exe", "/d", "/c", "npm run dev -- --strictPort"])
        wait_ready("localhost", 5173, "/api/health")
        print("[OK] Portal and backend connection verified.")
        os.startfile(PORTAL)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"[ERROR] Startup failed: {exc}")
        sys.exit(1)
