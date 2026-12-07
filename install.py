# -*- coding: utf-8 -*-
"""Install the router into Claude Code settings (or remove it). Standard library only.

  python install.py --dry-run                    show what would change (writes nothing)
  python install.py                              install into ~/.claude (settings.json is backed up first)
  python install.py --claude-dir <folder>        change the target folder (for testing)
  python install.py --uninstall                  remove only the entries the router added (other settings untouched)

The router itself is copied to <claude-dir>/rules-router/. An existing rules/situations.json is never overwritten.
Only settings.json entries that run the two scripts under rules-router/hooks/ belong to the router. Re-installing does not duplicate them.
"""
import argparse
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TAG = "rules-router"
COPY_ALWAYS = ["hooks"]           # overwritten every time (router updates)
COPY_ONCE = ["rules"]   # files the user edits; kept if present


def plan(router_dir, py):
    def cmd(script, *args):
        s = os.path.join(router_dir, "hooks", script).replace("\\", "/")
        return '"%s" -X utf8 "%s"%s' % (py.replace("\\", "/"), s, "".join(" " + a for a in args))

    def h(c, timeout=5):
        return {"type": "command", "command": c, "timeout": timeout}

    return {
        "UserPromptSubmit": [
            {"hooks": [h(cmd("always_floor.py"))]},
            {"hooks": [h(cmd("rules_router.py", "submit"))]},
        ],
        "SessionStart": [
            {"hooks": [h(cmd("always_floor.py"))]},
        ],
        "PreToolUse": [
            {"matcher": "Agent|Task", "hooks": [h(cmd("rules_router.py", "pretool"))]},
        ],
    }


OUR_SCRIPTS = (TAG + "/hooks/always_floor.py", TAG + "/hooks/rules_router.py")


def _ours(entry):
    # Match only the two scripts this installer registers, so an unrelated hook
    # whose command merely contains "rules-router" is left alone.
    def is_ours(c):
        c = (c or "").replace("\\", "/")
        return any(s in c for s in OUR_SCRIPTS)
    return any(is_ours(x.get("command")) for x in entry.get("hooks", []))


def merge(settings, new):
    hooks = settings.setdefault("hooks", {})
    for event, entries in new.items():
        cur = [e for e in hooks.get(event, []) if not _ours(e)]
        hooks[event] = cur + entries
    return settings


def strip(settings):
    hooks = settings.get("hooks", {})
    for event in list(hooks):
        hooks[event] = [e for e in hooks[event] if not _ours(e)]
        if not hooks[event]:
            del hooks[event]
    if not hooks:
        settings.pop("hooks", None)
    return settings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--claude-dir", default=os.path.join(os.path.expanduser("~"), ".claude"))
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args()

    cdir = os.path.abspath(a.claude_dir)
    router_dir = os.path.join(cdir, TAG)
    sp = os.path.join(cdir, "settings.json")
    try:
        settings = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    except Exception as e:
        print("Could not read settings.json (%s). Fix the broken JSON and run again." % e)
        return 1

    if a.uninstall:
        after = strip(json.loads(json.dumps(settings)))
        print("Removing: only the router entries (the router folder %s is left in place; delete it yourself if you do not need it)" % router_dir)
    else:
        after = merge(json.loads(json.dumps(settings)), plan(router_dir, a.python))
        print("Target: %s" % cdir)
        print("Router folder: %s (hooks are updated; rules are kept if present)" % router_dir)
        for ev, es in plan(router_dir, a.python).items():
            print("  %s: %d entries" % (ev, len(es)))
    if a.dry_run:
        print("--dry-run: nothing was written")
        return 0

    os.makedirs(cdir, exist_ok=True)
    if os.path.exists(sp):
        bak = sp + ".bak-" + time.strftime("%Y%m%d-%H%M%S")
        shutil.copy2(sp, bak)
        print("Backup: " + bak)
    if not a.uninstall:
        for d in COPY_ALWAYS + COPY_ONCE:
            src, dst = os.path.join(HERE, d), os.path.join(router_dir, d)
            if d in COPY_ONCE and os.path.exists(dst):
                print("Kept (already exists): " + dst)
                continue
            shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # Write to a temp file and swap it in, so an interrupted run cannot leave a half-written settings.json.
    tmp = sp + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(after, f, ensure_ascii=False, indent=2)
    os.replace(tmp, sp)
    print("Done. " + ("Removed." if a.uninstall else "Reopen Claude Code for it to take effect."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
