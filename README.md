# claude-code-rules-router

> Independent project by VECTOR MODS. Not affiliated with Anthropic.

**Claude Code forgets the rules you gave it. This makes it stop.**

You tell Claude Code "keep answers short", "never publish without asking", "test on a copy". Twenty messages later, or after a context summary, or inside a subagent, the rule is gone. Putting everything in CLAUDE.md does not fix it: the file gets long, and a rule buried on line 200 is a rule that is not read.

`claude-code-rules-router` keeps your rules in one JSON file and injects them with hooks at the moment they matter:

- **Always-on rules** are injected with every message and again at session start, so they survive long chats and summaries.
- **Scene rules** are injected only when your message matches a trigger. Mention "publish" and the publishing rules appear. Say nothing about it and they cost zero tokens.
- **Subagent briefs** get your binding rules appended automatically, and a brief that leaves out something you require is stopped once, with a message saying what is missing. Subagents are where rules usually get lost.
- **A rule floor**: when you state a new preference or correction, the model is told to write it into the rules file before doing the work, so it outlives the conversation.

Plain Python (standard library only, 3.9 or newer), JSON, and Claude Code hooks. No account, no server, no network access, no telemetry. Nothing is installed outside the folder you point it at.

## Install

```
git clone https://github.com/tomnexttech/claude-code-rules-router.git && cd claude-code-rules-router
python install.py --dry-run     # shows what would change, writes nothing
python install.py               # installs into ~/.claude (settings.json is backed up first)
```

Reopen Claude Code and send "hello". If `[Always-on rules]` appears at the top of the conversation context, it works.

Remove it with `python uninstall.py`. That removes only the hook entries it added; your other settings and hooks are kept (the file is rewritten as formatted JSON). A timestamped backup of `settings.json` is made on every install and uninstall.

To try it without touching your real settings, point it at any folder: `python install.py --claude-dir ./sandbox-claude`.

## Use

Edit `~/.claude/rules-router/rules/situations.json`:

```json
{
  "always": ["Answer with the conclusion first, in three sentences or fewer"],
  "subagent_bind": "Do not modify production files; test on a copy.",
  "scenes": [
    {
      "id": "publish",
      "prio": 90,
      "triggers": ["(?i)\\b(publish|post|send|release|deploy)\\b"],
      "inject": "The final press of publish, post or send is made by the user. Stop at the draft.",
      "must": []
    }
  ]
}
```

Check what a message would trigger, without starting a session:

```
python ~/.claude/rules-router/hooks/rules_router.py --check "please publish the release notes"
publish
```

Re-running `install.py` updates the hooks but never overwrites your edited rules file. A broken rules file or a hook error never blocks your conversation: the hook just stays silent.

Tests (19 checks, run in a temporary folder, never touching your real `~/.claude`):

```
python tests/test_router.py
```

## Free here, more in the paid kit

This repository is the free core. The full **Memory and Rules Kit** adds the parts that take a project from "rules are injected" to "rules are kept":

| | This repo (MIT) | Full kit |
|---|---|---|
| Rules file, injected by situation | yes | yes |
| Always-on rules at every message and at startup | yes | yes |
| Subagent briefs bound by your rules | yes | yes |
| Install / uninstall with automatic settings backup | yes | yes |
| Memory as one Markdown file per topic, with index, search, lint (flags rules that crept into memory) and JSON export | | yes |
| Request list that stops a "done" while a request is still open | | yes |
| Path gate for folders where new files must not land | | yes |
| Fully worked example rules and example memories, with a longer test suite | short example | full set |
| Guided setup on your machine, or rules written for your work | | optional |

The full kit, setup service and current prices: **https://tomnexttech.github.io/vector-store/**

I never ask for or read your API keys, tokens or `.env` files, for the kit or for setup.

## License

MIT. See [LICENSE](LICENSE). Independent project by VECTOR MODS; not affiliated with Anthropic.
