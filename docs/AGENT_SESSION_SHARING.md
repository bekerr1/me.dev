# Agent session sharing

A project is a named initiative that can span several repositories and
worktrees. Choose the project when starting a Codex session. The session's
working directory tells Codex where to work.

## Current workflow

Start the first prompt with a consistent project label, even when the work
moves between repositories.

```bash
cx '[payments-modernization] Trace webhook retries in the billing service'
```

To find sessions for that initiative, open `/agents`, press `/`, and search
for `payments-modernization`. Codex searches the saved prompt preview, so
the label is discoverable without a separate session list.
[Codex command center](https://developers.openai.com/codex/cli/slash-commands#manage-chats-with-agents)

For later analysis, create an export directory for the initiative.

```bash
mkdir -p "$HOME/codex-reviews/payments-modernization"
```

After the current turn finishes, export from inside the session. Use the
absolute path for your home directory and a filename specific to the task.

```text
/export /Users/bkerr/codex-reviews/payments-modernization/webhook-retries.md
```

[Codex Markdown export](https://developers.openai.com/codex/cli/slash-commands#export-a-conversation-with-export)

## Future automation

1. Add a Rex launcher that asks for a named project and starts Codex in the
   selected checkout. Set the native `projectId` alongside `cwd` through
   the experimental app-server API.
2. Connect a background collector to the same local app server over its
   Unix socket. Discover sessions with `thread/list` filtered by
   `projectId`, then fetch saved turns with `thread/turns/list` and
   `itemsView: "full"`. These calls read history without resuming sessions.
3. Store collected turns by project, thread, and turn ID so repeated reads
   update the same records. The analysis agent can read that directory to
   summarize work across repositories. The collector can render a Markdown
   export on demand.

Codex CLI 0.177.4 accepted two scratch sessions with different working
directories under the same project ID with zero registered roots. A second
client also discovered a scratch thread over the local Unix socket. If an
initiative needs its own on-disk Codex store, run its app server with a
dedicated `CODEX_HOME`.
[App-server protocol](https://learn.chatgpt.com/docs/app-server#message-schema)
· [Reading saved turns](https://learn.chatgpt.com/docs/app-server#list-thread-turns)
