"""Launch the persistent Chrome profile used by muse-cli."""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def chrome_executable():
    if sys.platform == "darwin":
        path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        if os.path.exists(path):
            return path
    for name in ("google-chrome", "chrome", "chromium", "chromium-browser"):
        path = shutil.which(name)
        if path:
            return path
    raise RuntimeError("Chrome/Chromium executable not found")


def profile_path(profile):
    if os.sep in profile or (os.altsep and os.altsep in profile):
        return Path(profile).expanduser()
    return Path.home() / ".patchright-cli" / "profiles" / profile


def cdp_ready(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1) as res:
            return bool(json.load(res))
    except Exception:
        return False


def terminate_profile(profile_dir):
    pattern = f"--user-data-dir={profile_dir}"
    out = subprocess.run(
        ["ps", "-ax", "-o", "pid=,command="], capture_output=True, text=True, check=True
    ).stdout
    pids = []
    for line in out.splitlines():
        pid_text, _, cmd = line.strip().partition(" ")
        if pattern in cmd and "Google Chrome" in cmd and pid_text.isdigit():
            pids.append(int(pid_text))
    for pid in sorted(set(pids), reverse=True):
        try:
            os.kill(pid, 15)
        except ProcessLookupError:
            pass
    deadline = time.time() + 8
    while time.time() < deadline:
        alive = []
        for pid in set(pids):
            try:
                os.kill(pid, 0)
                alive.append(pid)
            except ProcessLookupError:
                pass
        if not alive:
            return len(pids)
        time.sleep(0.25)
    return len(pids)


def launch(profile="muse01", port=29229, url="https://muse.ai/", restart=False):
    profile_dir = profile_path(profile).resolve()
    profile_dir.mkdir(parents=True, exist_ok=True)
    terminated = terminate_profile(str(profile_dir)) if restart else 0
    if cdp_ready(port) and not restart:
        return {"cdp": f"http://localhost:{port}", "already_running": True, "profile": str(profile_dir), "terminated": 0}
    args = [
        chrome_executable(),
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-infobars",
        "--disable-sync",
        "--disable-blink-features=AutomationControlled",
        "--password-store=basic",
        "--use-mock-keychain",
        url,
    ]
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    deadline = time.time() + 15
    while time.time() < deadline:
        if cdp_ready(port):
            return {"cdp": f"http://localhost:{port}", "already_running": False, "profile": str(profile_dir), "terminated": terminated}
        time.sleep(0.5)
    raise RuntimeError(f"Chrome did not expose CDP on localhost:{port}")
