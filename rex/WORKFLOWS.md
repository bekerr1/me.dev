# Rex workflow ideas

Use this page when a repeated step starts interrupting work. Write down the
manual sequence first, then compare it with the smallest useful Rex action.
The [keybinding reference](README.md) covers what is installed today.

## What works today

- `Ctrl-e N` opens a Code tab with Neovim and its file tree on the left and
  Claude Code (or Codex, see `~/.config/me/code-agent` in the README) on the right. Both
  start in the current terminal's directory.
- `Ctrl-e g` lists the repo's Git worktrees and opens that layout in the
  selected checkout. Each selection creates a new Code tab.
- [Neovim `Space c`](../docs/keybindings.md#agent-file-references-in-rex)
  adds the current file and line or Visual range to the Codex or Claude Code
  draft in the same tab.
- `Ctrl-e d` opens Telescope Git Status in a Review tab. If Review opens
  in the background, `Ctrl-e` plus its tab number switches to it. Inside
  Review, `Ctrl-p` resumes the last Telescope picker with its selection intact.
- `Ctrl-e a` cycles through panes in the current Rex session that report
  **Blocked** activity.
- `cx resume --all` finds Codex sessions by working directory. `cx queue`
  can hand a message to a session once you have its ID or exact name.
- [Neovim](../docs/keybindings.md#neovim-leader-is-space) handles open files,
  source navigation, and Go diagnostics through `gopls`.

## How to compare a workflow

1. **Trigger and payoff.** When would I reach for this? Which steps would I
   stop repeating? Try it manually on real work before reserving a key.
2. **Inputs.** Can I get the worktree, target pane, command, or session ID
   from the current context? Use a picker when more than one target makes sense.
3. **Which tool owns the state?** Rex owns the layout and running terminals,
   Git owns worktrees and diffs, Neovim owns files and quickfix, and Codex owns
   conversation history. A workflow that stays within one tool is usually
   easier to build and verify.
4. **Success in the app.** Decide where focus should land and what should be
   visible afterward. Test the actual keypress if the workflow depends on
   focus. Rex's server can mark a tab active while the Mac app still shows
   the previous one.

## Candidates

| Workflow | Viability | First experiment |
| --- | --- | --- |
| Return to a worktree already open | Small Rex extension. The current picker starts a fresh Code tab. Reusing one needs to match the checkout path, since two checkouts can have similar names. | When duplicate Code tabs become annoying, try finding an existing tab by worktree path before opening another. Check that both running panes are preserved. |
| Recover or hand off an agent session across worktrees | Codex already supports discovery and targeted messages. A searchable handoff list could connect a task, checkout path, session ID, and next step. | Name a few sessions and use `cx resume --all` and `cx queue` manually. Add a shared list only if finding the right session stays hard. |
| Run tests below the editor | Rex can start a command in a split, leave the editor focused, and keep the output after exit. The command and working directory are project choices. | During Go onboarding, record the test command you actually repeat, including the package or flags. Try it in a Rex split before assigning a shortcut. |
| Jump from a failing build to source | Neovim already has quickfix. A background Rex runner would need to pass diagnostics with usable paths and line numbers to the right Neovim instance. | Use `:make` or `:cfile` on one real build failure. If quickfix helps, test whether the same output can populate it from a Rex pane. |
| Read terminal output in Neovim | Small Rex action. `rex capture --trim --unwrap` can take a snapshot from a terminal pane. Full-screen programs use an alternate screen, which has no scrollback. | Capture a real stack trace or build log and open it as a read-only buffer. Check whether `/` and visual selection save time over Rex copy mode. |
| Find jobs that need attention | `Ctrl-e a` jumps to blocked panes in the current session. Rex's Activity views also show other reported states. Tests would need a wrapper to report running, pass, or fail. | If checking test jobs across tabs becomes a routine, have one test command report status and see whether it is easier to find. |
| Compare two agent attempts | Git already compares branches or patch series. A Rex picker could help select the two worktrees and open the result for review. | When two attempts exist for the same task, try `git diff <branch-a> <branch-b>` on their committed changes. Note whether you usually want changed files, patch history, or both. |

## Note a real example

| Prompt | Example |
| --- | --- |
| When does the friction happen? | After reviewing a Codex change, I run the same package's tests and look for the first failure. |
| What do I do today? | Move to a shell, run the test command, find the failing path, and open it in Neovim. |
| What should one action do? | Preserve the editor, start the test in the correct checkout, and leave its output available. |
| What do I still need to learn? | Which test command I repeat and whether its failures include usable source locations. |
| What's the smallest trial? | Run it manually in a lower split. Add a shortcut after the command settles. |

References: [Rex CLI](https://www.superlogical.com/rex/docs/automate/cli),
[custom actions](https://www.superlogical.com/rex/docs/customize/actions),
[program status](https://www.superlogical.com/rex/docs/build/program-status).
