# AGENTS.md (me.dev)

Project rules for this repo. They add to the global rules in
`agents/AGENTS.md` and override them where they conflict.

## This repo is the source of truth

`me install` deploys this repo onto other machines. A change that only exists
in a live file on this machine is lost on the next one.

- Anything that should persist belongs in a tracked file here, wired in by
  `install.d/`. Decide where it lives before changing anything.
- Do not hand-edit app-owned state outside the repo (`~/.claude.json`,
  `~/.codex/config.toml`, `~/.config/rex/`, and similar) as the real fix.
  Those files mix settings with caches, tokens and history, and running
  sessions rewrite them. If a one-off edit is the only way to test something,
  say so first: name the file, back it up outside the scratchpad, make it
  reversible, and say whether the change is tracked.
- When one setting spans several harnesses, do it the same way for each, or say
  why one differs.

## This repo is public

Keep employer-specific details out of it: internal hostnames and URLs, proxy
addresses, and text from internal docs. Use placeholders in tracked files and put
the real values in `~/.config/me/remote-notes.md`, which is not tracked.

## Trust and permissions

Trust dialogs, permission allow lists and auto-approval settings are security
decisions. State the scope (which paths, which harnesses, which machines) and
what it stops prompting for, then get agreement before applying it, even
when the request already names the setting.

Claude's trust lives in `~/.claude.json`, which cannot be linked. Add repos
with `me trust add`, which updates `agents/claude/trusted-paths`; never edit
`~/.claude.json` by hand.

## Rex

After editing `rex/init.lua`, run `rex config check` then `rex config reload`.
Say so if a change needs a server restart instead.

## Files tools write into tracked files

Codex and Claude write machine state into some tracked files (for example hook
trust hashes in `agents/codex/brendank.config.toml`). Leave those hunks out of
your commits unless asked, and mention them.
