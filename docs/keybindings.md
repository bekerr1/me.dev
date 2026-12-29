# Keybindings

## Rex

See the [Rex keybindings](../rex/README.md) for pane navigation, resize mode,
and the Neovim review workflow.

## tmux (prefix `C-e`)

`C-e` then the key, unless marked otherwise. `-r` keys repeat without
re-pressing the prefix.

### Windows

| Key | Action |
| --- | --- |
| `t` | New window, prompts for a name, appended at the end |
| `T` | New window at the index you type. If that index is taken, the rest shift right; if it's past the end, the window is created there and the gap is kept |
| `A` | Rename the current window (pre-filled) |
| `C-e` | Last window, the flip between the two you are actually using |
| `h` / `l` | Previous / next window |
| `H` / `L` | Move the current window left / right (`-r`) |
| `w` | Visual window and session picker |
| `X` | Kill the window, with confirmation |
| `1`-`9` | Jump to window by index |

### Panes

| Key | Action |
| --- | --- |
| `\|` or `%` | Split left/right, same directory |
| `-` or `"` | Split top/bottom, same directory |
| `j` `k` `n` `o` | Focus down / up / left / right (`-r`) |
| `←` `↓` `↑` `→` | Resize (`-r`) |
| `z` | Zoom the pane |
| `Space` | Cycle layout |
| `x` | Kill the pane |

### Sessions

| Key | Action |
| --- | --- |
| `S` | New session, prompts for a name |
| `(` / `)` | Previous / next session |
| `d` | Detach |

From the shell: `tms [name]` attach-or-create (defaults to the directory name),
`tmls` list, `tmks <name>` kill, `tmw <name> [index]` new window, `tmp` fuzzy
session picker.

### Copy mode

| Key | Action |
| --- | --- |
| `Enter` | Enter copy mode |
| `v` | Begin selection |
| `C-v` | Rectangle toggle |
| `y` | Copy and exit |
| `/` | Incremental search **up** through scrollback |
| `?` | Incremental search down |

### Persistence

| Key | Action |
| --- | --- |
| `C-s` | Save the whole session tree now |
| `C-r` | Restore it |

tmux-continuum also saves every 15 minutes and restores automatically when the
tmux server starts, so a reboot does not cost you your sessions. Window indices
and names survive exactly, including deliberate gaps; pane contents come back
too, so a restored window looks like the one you left.

Coding agents are deliberately **not** restarted on restore. Only the shell,
its working directory, and editors/pagers come back. Restoring the cwd is the useful part;
relaunching claude/codex/pi across every agent window on every boot is not.

Snapshots live in `~/.local/share/tmux/resurrect`.

### Nested tmux (`F12`, no prefix)

`F12` makes the **outer** tmux ignore every key, so all input reaches whatever
tmux is inside: a nested local server, or one at the far end of an ssh session.
The status bar collapses to a dim `OFF` marker so there is never any doubt about
which server is listening. `F12` again takes control back.

`C-e N` opens a genuinely nested tmux server on its own socket, for trying a
config change without disturbing the session you are working in.

## neovim (leader is `Space`)

### Movement

| Key | Action |
| --- | --- |
| `J` / `K` | 15 lines down / up, recentred |
| `n` / `N` | Next / previous match, recentred |
| `C-d` / `C-u` | Half page, recentred |
| `<leader>j` | Join lines (what `J` normally does) |

### Files and windows

| Key | Action |
| --- | --- |
| `C-n` | Toggle the file tree, revealing the current file |
| `H` / `L` | Previous / next open file in Normal mode |
| `C-t` then `1`–`9` | Jump to that number in the open-file bar in Normal mode |
| `X` | Close the current open file in Normal mode, keeping splits open |
| `ss` | Save |
| `QQ` | Quit |
| `Esc` | Clear search highlight |
| `C-h/j/k/l` | Move between splits |

The bar at the top shows open files by buffer position and highlights the
current file. `X` leaves unsaved changes open. Use `gt` and `gT` to switch
actual Neovim tab pages and `:tabclose` to close one.

While the file tree is open, it expands folders and selects the focused file
under its root as you switch buffers or focus a different split.

### Agent file references in Rex

Press `Space c` on a saved file to add a reference like `internal/auth.go:27`
to the Codex or Claude Code draft in the same Rex tab. Select lines in Visual
mode and press `Space c` for a range such as `internal/auth.go:27-46`. Rex
finds the agent from its process, or from its activity report when a login
wrapper hides the process name. In the first case it uses a path relative to
the agent's working directory when possible. In the second it uses the
absolute path. If the tab has more than one agent pane, nothing is pasted.
Neovim keeps focus while the agent holds the draft for you to review and
submit.

### Markdown

Press `Space m` in Normal mode to toggle rendered Markdown in the current
buffer. Markdown opens in source view. With rendering on, Insert mode shows
the source while you edit.

On macOS, press `Space p` in Normal mode to open a foreground Quick Look
preview of the current Markdown file or the file under the cursor in NvimTree.
Press `Esc` to close it. QLMarkdown renders the saved file, so save your edits
first to include them in the preview.

### Find (`<leader>f`)

| Key | Action |
| --- | --- |
| `ff` | Find files |
| `fg` | Live grep (ripgrep) |
| `fw` | Grep the word under the cursor |
| `fb` | Buffers |
| `fr` | Recent files |
| `fc` | Fuzzy find in this buffer |
| `fd` | Diagnostics |
| `fh` | Help tags |

Use `Space f f` for filename or path fragments such as `auth handler`, and
`Space f g` for text or a regex inside files. Use `Space f w` to search for
the word under the cursor. These searches start from Neovim's current working
directory. Run `:pwd` to check it.

Inside a picker, `C-j` and `C-k` move, `Enter` opens, and `Esc` closes.
`C-q` sends results to quickfix. Use `:cnext` and `:cprev` to visit them.

### Quickfix

Move with `j` and `k` in the quickfix list to see each location in a floating
preview up to 16 lines tall. Press `Enter` to open the location or `o` to open
it and close the list. In Normal mode, `Space q` closes quickfix and location
list windows in the current tab from any split. Use `P` to toggle automatic
previews.

### Language servers

With `gopls` installed, Neovim attaches it automatically in Go projects.
Run `:checkhealth vim.lsp` to check the connection.
Use `:Telescope lsp_dynamic_workspace_symbols` to search for a Go function,
method, or type by name across the workspace.

| Key | Action |
| --- | --- |
| `gd` | Go to definition |
| `<leader>k` | Show symbol documentation |
| `gri` | Find implementations |
| `grr` | Find references |
| `Ctrl-o` / `Ctrl-i` | Back / forward through code jumps only |
| `grn` | Rename a symbol |
| `gra` | Show code actions |
| `C-x C-o` (Insert mode) | Request completion |
| `<leader>e` | Show diagnostics for the current line |

`Ctrl-o` and `Ctrl-i` follow jumps made with `gd`, `gri`, and `grr`, and skip
searches, `gg`, `G`, and other motions. They work in every buffer, and each split
has its own history. Use `:jumps` to see Vim's full jump list.

In OpenAPI YAML, put the cursor on a `$ref` line and press `gd` to jump to the
referenced key in the same file or another local YAML file. Press `Ctrl-o`
to jump back. The managed `neovim-plugins` bundle supplies this language server.

### Git (`<leader>g`)

| Key | Action |
| --- | --- |
| `gs` | Open the Telescope Git Status picker |
| `gc` | Browse repository commits on the current branch |
| `gl` | Browse the current file's Git log |
| `]c` / `[c` | Next / previous hunk |
| `gp` | Preview hunk |
| `gS` | Stage hunk (works on a visual selection too) |
| `gr` | Reset hunk |
| `gb` | Toggle line blame |
| `gd` | Diff this file |

In either history picker, press `Enter` to open the selected commit's full
patch in a read-only tab. Use normal Vim motions to review it and `q` to
return to the editor. Run `:Telescope resume` to return to the picker.

### Registers

Deletes go to the black hole register, so a yank survives an intervening
delete. `<leader>d` deletes normally when you want the text back, and `p` in
visual mode pastes the last *yank* rather than the last delete.

### Selection

`Enter` grows the selection by syntax node (expression → statement → block),
`Backspace` shrinks it.

## Cursor / VS Code

The same motions apply through the vscode-neovim extension: `J`/`K` travel,
`ss` saves, `d` does not clobber the yank register. Plus `C-n` explorer,
`H`/`L` previous/next editor, `C-f` last editor, `C-t` terminal.

Terminal bindings map onto the host's equivalents: `C-h/j/k/l` move between
editor groups and panels, the `<leader>f` family opens Cursor's pickers
(quick open, search, open editors, recent, find, problems), `]c`/`[c` and
`<leader>g` act on git changes, `<leader>e` shows the hover with diagnostics.
`<leader>fh` has no equivalent.

## git

`git commit` opens a plugin-free nvim with a 72-column ruler and spell check.
`J`/`K` and `ss`/`QQ` work; nothing else is loaded.

| Alias | Command |
| --- | --- |
| `gs` | `git status -sb` |
| `gd` / `gds` | diff / staged diff |
| `ga` / `gap` | add / add -p |
| `gc <msg>` | commit -m |
| `gch` | checkout |
| `gb` | branch |
| `glo` | oneline graph, last 20 |
| `gp` / `gpl` | push / pull |
| `grc` / `gpc` | rebase / cherry-pick --continue |
| `gmreb` | interactive rebase onto the default branch |
| `pullmain` | update the default branch without leaving yours |
