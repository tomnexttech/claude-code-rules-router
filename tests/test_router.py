# -*- coding: utf-8 -*-
"""Install and behaviour tests. Uses a temporary folder only and never touches your real ~/.claude.
  python tests/test_router.py
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
results = []
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("OK   " if cond else "NG   ") + name + ((" : " + detail) if (detail and not cond) else ""))


def run(args, stdin=""):
    p = subprocess.run([PY, "-X", "utf8"] + args, input=stdin, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


def count_ours(s):
    return sum(1 for ev in s.get("hooks", {}).values() for e in ev for x in e["hooks"] if "rules-router" in x["command"])


def main():
    tmp = tempfile.mkdtemp(prefix="rules-router-test-")
    cdir = os.path.join(tmp, "claude")
    os.makedirs(cdir)
    sp = os.path.join(cdir, "settings.json")
    json.dump({"model": "x", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}}, open(sp, "w"))
    inst = os.path.join(ROOT, "install.py")

    before = open(sp, encoding="utf-8").read()
    rc, out, _ = run([inst, "--claude-dir", cdir, "--dry-run"])
    check("dry-run does not change settings", rc == 0 and open(sp, encoding="utf-8").read() == before and not os.path.exists(os.path.join(cdir, "rules-router")))

    rc, out, err = run([inst, "--claude-dir", cdir])
    s = json.load(open(sp, encoding="utf-8"))
    check("install finishes", rc == 0, err[-200:])
    check("existing settings and existing hooks are kept", s.get("model") == "x" and any("echo mine" in x["command"] for e in s["hooks"]["Stop"] for x in e["hooks"]))
    check("4 router hooks are registered", count_ours(s) == 4, str(count_ours(s)))
    check("a backup is made", any(f.startswith("settings.json.bak-") for f in os.listdir(cdir)))
    home = os.path.join(cdir, "rules-router")
    check("files are copied", all(os.path.exists(os.path.join(home, p)) for p in ["hooks/rules_router.py", "hooks/always_floor.py", "rules/situations.json"]))

    # user edits to the rules survive a re-install
    rp = os.path.join(home, "rules", "situations.json")
    r = json.load(open(rp, encoding="utf-8"))
    r["always"].append("MY-OWN-RULE")
    json.dump(r, open(rp, "w", encoding="utf-8"))
    run([inst, "--claude-dir", cdir])
    s2 = json.load(open(sp, encoding="utf-8"))
    check("re-install does not duplicate hooks", count_ours(s2) == 4, str(count_ours(s2)))
    check("re-install keeps the user's edited rules", "MY-OWN-RULE" in open(rp, encoding="utf-8").read())

    def hook_cmd(event, key):
        for e in s["hooks"][event]:
            for x in e["hooks"]:
                if key in x["command"]:
                    return x["command"]

    def fire(event, key, payload):
        p = subprocess.run(hook_cmd(event, key), input=json.dumps(payload), capture_output=True, text=True, encoding="utf-8", shell=True)
        return p.returncode, p.stdout

    rc, out = fire("UserPromptSubmit", "always_floor.py", {"prompt": "hello", "hook_event_name": "UserPromptSubmit"})
    check("always-on rules are injected", rc == 0 and "[Always-on rules]" in out and "conclusion first" in out, out[:120])
    rc, out = fire("SessionStart", "always_floor.py", {"hook_event_name": "SessionStart"})
    check("always-on rules are injected at session start", "[Always-on rules]" in out and "[Rule floor]" not in out, out[:120])

    rc, out = fire("UserPromptSubmit", "rules_router.py", {"prompt": "Please publish the release notes"})
    d = json.loads(out) if out.strip() else {}
    check("a matching scene injects its rules", "Publish and send rules" in json.dumps(d), out[:120])
    check("only the matched scene is injected", "Brief rules" not in json.dumps(d))

    rc, out = fire("UserPromptSubmit", "rules_router.py", {"prompt": "What is the weather today"})
    check("no match, no output", rc == 0 and out.strip() == "", out[:80])

    rc, out = fire("UserPromptSubmit", "rules_router.py", {"prompt": "<system-reminder>publish</system-reminder>"})
    check("tool-generated messages are ignored", out.strip() == "", out[:80])

    long_prompt = "Research competitor prices and list them in a table. " + "The scope is three domestic companies. " * 5
    ev = {"tool_name": "Agent", "session_id": "t1", "tool_input": {"prompt": long_prompt}}
    rc, out = fire("PreToolUse", "rules_router.py", ev)
    d = json.loads(out)
    check("a brief missing a must is stopped once", d["hookSpecificOutput"]["permissionDecision"] == "deny", out[:200])
    rc, out = fire("PreToolUse", "rules_router.py", ev)
    d = json.loads(out)
    upd = d["hookSpecificOutput"].get("updatedInput", {}).get("prompt", "")
    check("the same brief sent again passes, with binding and always-on rules added", d["hookSpecificOutput"]["permissionDecision"] == "allow" and "[Binding" in upd and "[Always-on rules" in upd, out[:200])

    rc, out, _ = run([os.path.join(home, "hooks", "rules_router.py"), "--check", "please", "publish"])
    check("--check lists the matching scene", out.strip() == "publish", out)

    bad = os.path.join(tmp, "bad.json")
    open(bad, "w").write("{ broken")
    p = subprocess.run([PY, "-X", "utf8", os.path.join(home, "hooks", "rules_router.py"), "submit"], input=json.dumps({"prompt": "publish"}),
                       capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, ROUTER_RULES=bad))
    check("a broken rules file never breaks the conversation", p.returncode == 0 and p.stdout.strip() == "", p.stdout + p.stderr)

    rc, out, _ = run([os.path.join(ROOT, "uninstall.py"), "--claude-dir", cdir])
    s3 = json.load(open(sp, encoding="utf-8"))
    left = [x["command"] for ev in s3.get("hooks", {}).values() for e in ev for x in e["hooks"]]
    check("uninstall removes only the router entries and keeps the original hook", left == ["echo mine"] and s3.get("model") == "x", str(left))

    ok = sum(results)
    print("\n%d / %d passed" % (ok, len(results)))
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
