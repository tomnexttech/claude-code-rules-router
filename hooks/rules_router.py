# -*- coding: utf-8 -*-
"""Hook that injects situational rules automatically (source of truth = rules/situations.json).

  python rules_router.py submit    UserPromptSubmit: put only the rules of the matched scenes into additionalContext
  python rules_router.py pretool   PreToolUse (Agent|Task): automatically append the always-on rules and the binding
                                   to a subagent brief. If a scene's must is missing, stop it once
  python rules_router.py --check <message>   show which scenes match (to check after writing rules)

The table is read-only. A failure never stops the conversation (exceptions are swallowed and the call passes through).
"""
import hashlib
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C

MAX_SCENES = 3
MAX_CHARS = 6000


def _compile(t):
    """Python 3.11 rejects an inline (?i) in the middle. Move it to the front and rebuild; skip only patterns that still fail."""
    try:
        return re.compile(t)
    except re.error:
        try:
            return re.compile("(?i)" + t.replace("(?i)", ""))
        except re.error:
            return None


def load_scenes():
    out = []
    for s in C.load_rules().get("scenes", []):
        s["_re"] = [r for r in (_compile(t) for t in s.get("triggers", [])) if r]
        out.append(s)
    return out


def match(scenes, text):
    hits = []
    for s in scenes:
        n = sum(1 for r in s["_re"] if r.search(text))
        if n:
            hits.append((n, s.get("prio", 0), s))
    hits.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [h[2] for h in hits]


def build_inject(scenes):
    out, total = [], 0
    for s in scenes[:MAX_SCENES]:
        t = s.get("inject", "")
        room = MAX_CHARS - total
        if room < 120:
            break
        if len(t) > room:   # new rules are appended at the end, so keep the head and the tail and cut the middle
            head = t[: room // 4]
            tail = t[-(room - len(head) - 3):]
            t = head + " ... " + tail
        out.append(t)
        total += len(t) + 1
    return "\n".join(out)


def submit(ev):
    text = ev.get("prompt") or ""
    if not C.is_human(text):
        return
    scenes = match(load_scenes(), text)
    if not scenes:
        return
    ctx = "Scene rules (injected automatically from situations.json)\n" + build_inject(scenes)
    C.emit({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ctx}})


def missing_rules(scenes, text):
    out = []
    for s in scenes[:2]:
        for m in s.get("must", []):
            if m.get("when") and not re.search(m["when"], text):
                continue
            if not re.search(m["pat"], text):
                out.append((s["id"], s.get("name", s["id"]), m["rule"]))
    return out


def _state_path():
    return os.path.join(C.STATE_DIR, "router_state.json")


def _state():
    try:
        with open(_state_path(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save(st):
    try:
        os.makedirs(C.STATE_DIR, exist_ok=True)
        cut = time.time() - 86400
        with open(_state_path(), "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in st.items() if v > cut}, f)
    except Exception:
        pass


def pretool(ev):
    ti = ev.get("tool_input") or {}
    prompt = ti.get("prompt")
    if not isinstance(prompt, str):
        return
    rules = C.load_rules()
    new = prompt.rstrip()
    bind = rules.get("subagent_bind")
    if bind and "[Binding" not in new:
        new += "\n\n[Binding (added automatically)] " + str(bind)
    always = [str(x) for x in (rules.get("always") or [])]
    if always and "[Always-on rules" not in new:
        new += "\n\n[Always-on rules (added automatically)] " + " / ".join(always)
    # if a scene rule is missing from the brief, stop once per identical brief
    scenes = match(load_scenes(), prompt) if len(prompt) >= 80 else []
    miss = missing_rules(scenes, prompt) if scenes else []
    if miss:
        h = hashlib.sha1(prompt.encode("utf-8", "ignore")).hexdigest()[:12]
        keys = ["%s|%s|%s" % (ev.get("session_id") or "", sid, h) for sid, _, _ in miss]
        st = _state()
        if any(k not in st for k in keys):
            for k in keys:
                st[k] = time.time()
            _save(st)
            lines = ["- [%s] %s" % (name, rule) for _, name, rule in miss[:5]]
            reason = "Scene rules: this brief is missing the following. Add them briefly and send again (stops once per identical brief).\n" + "\n".join(lines)
            C.emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                           "permissionDecisionReason": reason}})
            return
    if new != prompt.rstrip():
        upd = dict(ti)
        upd["prompt"] = new
        C.emit({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": upd}})


def main():
    a = sys.argv[1:]
    if a and a[0] == "--check":
        ms = match(load_scenes(), " ".join(a[1:]))
        print(", ".join(s["id"] for s in ms) or "(no scene matches)")
        return
    mode = a[0] if a else "submit"
    ev = C.read_event()
    try:
        {"submit": submit, "pretool": pretool}.get(mode, lambda e: None)(ev)
    except Exception:
        pass


if __name__ == "__main__":
    main()
