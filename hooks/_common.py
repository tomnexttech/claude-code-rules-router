# -*- coding: utf-8 -*-
"""Small shared helpers for the hooks. Paths are relative to the router folder (one level above hooks), so it works wherever it is placed."""
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
except Exception:
    pass

KIT = os.environ.get("ROUTER_HOME") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_PATH = os.environ.get("ROUTER_RULES") or os.path.join(KIT, "rules", "situations.json")
STATE_DIR = os.environ.get("ROUTER_STATE") or os.path.join(KIT, "state")


def read_event():
    try:
        raw = sys.stdin.read()
        return json.loads(raw) if raw.strip() else {}
    except Exception:
        return {}


def load_rules():
    try:
        with open(RULES_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False))


def is_human(text):
    t = (text or "").lstrip()
    return bool(t) and not t.startswith(("<", "[Image", "Stop hook feedback", "This session is being continued"))
