# -*- coding: utf-8 -*-
"""Injects the always-on rules ("always" in rules/situations.json) at every request and right after a summary or restart.

Register on UserPromptSubmit and SessionStart. When the user states a rule change, one more sentence (RECORD) tells the
model to write it to situations.json instead of letting it vanish with the conversation.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as C

RECORD = ("[Rule floor] If this message contains an instruction, a rule change, a correction or a preference, write it to the rules file before doing the work: "
          "rules that apply every time go in 'always' of %s, situational ones in 'scenes' of the same file." % C.RULES_PATH)


def main():
    ev = C.read_event()
    event = str(ev.get("hook_event_name") or "")
    rules = C.load_rules()
    always = [str(x) for x in (rules.get("always") or [])][:30]
    out = []
    if always:
        out.append("[Always-on rules] " + " / ".join(always))
    if event != "SessionStart":
        out.append(RECORD)
    if out:
        print("\n".join(out))


if __name__ == "__main__":
    main()
