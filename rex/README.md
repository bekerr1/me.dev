# Rex keybindings

Press `Ctrl-e`, then press the next key shown. Uppercase letters mean Shift
plus that letter.

See [Rex workflow ideas](WORKFLOWS.md) for experiments and ways to compare them.

| Sequence | Action |
| --- | --- |
| `Ctrl-e h` | Focus the pane to the left |
| `Ctrl-e j` | Focus the pane below |
| `Ctrl-e k` | Focus the pane above |
| `Ctrl-e l` | Focus the pane to the right |
| `Ctrl-e H` | Move the current pane left |
| `Ctrl-e J` | Move the current pane down |
| `Ctrl-e K` | Move the current pane up |
| `Ctrl-e L` | Move the current pane right |
| `Ctrl-e n` | Go to the next tab |
| `Ctrl-e p` | Go to the previous tab |
| `Ctrl-e Ctrl-e` | Switch to the last tab you used |
| `Ctrl-e 1` through `Ctrl-e 9` | Jump to that tab position in the current session |
| `Ctrl-e a` | Jump to the next pane waiting for your input |
| `Ctrl-e N` | Open a Code tab with Neovim and a coding agent |
| `Ctrl-e g` | Pick a Git worktree and open its Code tab |
| `Ctrl-e w` | Enter resize mode |
| `Ctrl-e d` | Open Telescope Git Status in a Review tab |
| `Ctrl-e D` | Open a branch comparison in a Diffview tab |

In resize mode, press the arrow keys as many times as needed to move the split
divider. Each press moves it by 5% of the split. Other keys are ignored until
you press `Esc` to return to typing.

Tab numbers follow the current order from left to right, starting at 1.
Hold Ctrl and tap `e` twice to swap between the two most recently used tabs,
including tabs in different Rex sessions.

If returning to a tab puts focus on its agent pane, press `Cmd-.` to leave
the sidebar's Activity mode. The regular tab list restores the pane you last
focused in that tab.

`Ctrl-e a` cycles through panes in the current session that report **Blocked**
activity, such as a program waiting for a decision or approval. If no pane
reports that state, focus stays where it is. For a proactive signal, enable
notifications for **Blocked** in Rex's **Settings → Notifications → Program
Activity**.

`Ctrl-e m` is not bound.

## Starting a coding tab

Press `Ctrl-e N` to start both panes in the current terminal's working directory.
Neovim opens on the left with the file tree visible. `Ctrl-n` still toggles the
tree. Claude Code opens on the right with the same settings, model and effort
as `cc`. To open Codex with the `brendank` profile (the same profile as `cx`)
instead, run `echo codex > ~/.config/me/code-agent`. Delete the file or write
`claude` to go back. Rex reads the file each time, so there is no reload. An
unknown value shows an error and opens nothing.

## Creating worktrees with `wt`

```sh
wt <branch> [--base REF] [--prompt TEXT]
```

Run it inside a repo, in a Rex pane. It creates `~/dev/worktrees/<repo>/<branch>`
(set `WT_ROOT` to move the root), then opens a Code tab there with the agent from
`~/.config/me/code-agent`. An existing branch is checked out as is. A new branch
starts from `--base`, else the remote's default branch, else the current commit.
If the worktree already exists, `wt` just opens its tab. `--prompt` becomes the
new agent's first message, which is how you hand the task over. A running agent
session cannot move directories, so the new tab always starts a fresh agent.

An agent can run `wt` itself. It calls the `open_worktree_tab` Rex action, which
takes an absolute path, a tab label and a prompt.

## Switching worktrees and finding Codex sessions

From a Git repository, press `Ctrl-e g` to browse its existing worktrees by
branch and path. The picker marks your current worktree. Press `Enter` to
open a new Code tab rooted at the selected checkout, or `Esc` to cancel.
The tab shows the branch name, or the directory name for a detached checkout.

In a shell, `cx resume --all` lists Codex sessions across working directories
and shows the directory for each session. Use `cx resume <session-id>` to
continue a specific session, or `cx queue --thread <id-or-name> --message "..."`
to send a handoff to another session. Each session keeps its own history.

## Reviewing changes

From a pane in a Git worktree, press `Ctrl-e d` to open the Review tab. If it
opens in the background, use a tab shortcut to switch to it. Review starts
read-only Neovim with Telescope Git Status. Use `Ctrl-j` and `Ctrl-k`
to browse changes and `Enter` to open a file. From the file, press `Ctrl-p` in
Normal mode to resume the last Telescope picker with its search and selection
intact. Press `Space g s` for a fresh Git Status picker. When done, leave the
picker with `Esc` and run `:qa` to close the tab.

Press `Ctrl-e D` to open a dedicated Diffview tab at the root of the current
Git worktree. It tries `origin/HEAD`, `origin/main`, `origin/master`, `main`,
and `master` in that order, then compares the shared ancestor to `HEAD`. If
there is no shared ancestor, Diffview opens the working tree changes. This
shortcut requires Diffview in Neovim. The two code panes share the available
width when the terminal resizes, and `Ctrl-w =` balances them on demand. Run
`:qa` to close the Rex tab when finished.

## Previewing Markdown

On macOS, the managed `qlmarkdown` tool installs a renderer for Quick Look.
Open QLMarkdown once after installation to register its extension. In a Rex
shell, run `printf '%s\n' "$PWD/README.md"`, hover over the path, and press
`Cmd-Y` to preview it.

In Neovim, `Space p` opens the selected Markdown file in a foreground macOS
Quick Look window. See the [Neovim Markdown shortcuts](../docs/keybindings.md#markdown).

## Editing and reloading

The source files live in this repository's `rex/` directory. `me sync` links
`~/.config/rex/init.lua` and `~/.config/rex/README.md` to them when `rex` is
selected in `tools.local.yaml` (see the main README). Edit the repository files,
or edit through the symlinks while preserving them.
Update this reference whenever a binding changes. Add new workflow features
one at a time so they can be tried before adding more.

Validate and reload after editing:

```sh
rex config check
rex config reload
```

Use `rex -C CLIENT keymap` to inspect the app's effective bindings and diagnostics.
Find the client with `rex client ls`.
