"""The ledger is the feed's memory between runs. It is committed, so every daily change to it
is a diff a person can read."""

import json

import config


def load():
    if config.LEDGER_FILE.exists():
        return json.loads(config.LEDGER_FILE.read_text())
    return {"accounts": {}, "indexes_read": []}


def save(ledger):
    config.LEDGER_FILE.parent.mkdir(exist_ok=True)
    config.LEDGER_FILE.write_text(json.dumps(ledger, indent=1, sort_keys=True) + "\n")


def overrides():
    if config.OVERRIDES_FILE.exists():
        return {k: v for k, v in json.loads(config.OVERRIDES_FILE.read_text()).items() if not k.startswith("_")}
    return {}


def log_run(stats):
    with config.RUNS_FILE.open("a") as f:
        f.write(json.dumps(stats, sort_keys=True) + "\n")
