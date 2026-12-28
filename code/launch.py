"""Starts Karmarkarillionaire on this computer and opens it in the browser."""
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 8517
URL = f"http://localhost:{PORT}"


def running():
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


if running():
    webbrowser.open(URL)
    sys.exit()

server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "code/app.py", "--server.port", str(PORT),
                           "--server.address", "localhost", "--server.headless", "true"], cwd=ROOT)
while server.poll() is None and not running():
    time.sleep(0.3)
if server.poll() is None:
    webbrowser.open(URL)
    print("\nKarmarkarillionaire is running. Close this window to stop the game.\n")
sys.exit(server.wait())
