"""Persistent Muse account registry for switching browser profiles."""
import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".muse-cli"
ACCOUNTS_FILE = CONFIG_DIR / "accounts.json"
ACTIVE_FILE = CONFIG_DIR / "active_account"

DEFAULT_ACCOUNTS = {
    "muse01": {"email": "mtem16557@gmail.com", "profile": "muse01", "port": 29229},
    "pixel": {"email": "pixel.txl@gmail.com", "profile": "muse-pixel", "port": 29231},
    "thaomtam": {"email": "thaomtam@gmail.com", "profile": "muse-thaomtam", "port": 29232},
}


def load_accounts():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not ACCOUNTS_FILE.exists():
        save_accounts(DEFAULT_ACCOUNTS)
        return dict(DEFAULT_ACCOUNTS)
    with open(ACCOUNTS_FILE) as f:
        return json.load(f)


def save_accounts(accounts):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = ACCOUNTS_FILE.with_suffix(".tmp")
    with open(tmp, "w") as f:
        json.dump(accounts, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, ACCOUNTS_FILE)


def active_name():
    accounts = load_accounts()
    if ACTIVE_FILE.exists():
        name = ACTIVE_FILE.read_text().strip()
        if name in accounts:
            return name
    return "muse01" if "muse01" in accounts else sorted(accounts)[0]


def set_active(name):
    accounts = load_accounts()
    if name not in accounts:
        raise KeyError(f"unknown Muse account {name!r}; have {sorted(accounts)}")
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    ACTIVE_FILE.write_text(name + "\n")
    return accounts[name]


def active_account():
    accounts = load_accounts()
    name = active_name()
    return name, accounts[name]
