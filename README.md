# me

One repo for the whole development environment: shell, git, tmux, neovim, and
the agent harness configuration. Clone it on any machine (macOS, Linux, or a box you only ever reach over ssh),
run one command, and be productive.

Start by generating a **machine-local selection**, then delete the tools you
do not want before installing anything:

```bash
./bin/me tools init       # creates tools.local.yaml with every supported tool
# Edit tools.local.yaml and delete unwanted entries.
./bin/me tools            # inspect selected tools and existing installations
./bin/me plan             # preview; no installations or persistent state changes
./bin/me install          # apply the remaining selections
./bin/me doctor           # verify the selected setup
```

Python 3 is required (no extra Python packages). On macOS, install Xcode Command
Line Tools and Homebrew first if you need new system packages. Existing tools
and apps can be reused, including Docker Desktop and Cursor app bundles whose
launchers are not on PATH. On a fresh Linux machine, install Git and Python 3
through the OS package manager before cloning this repo. Linux Rust builds
also need a system C compiler at `/usr/bin/cc` (installed separately).

## Local tool selection

`tools.local.yaml` is gitignored and specific to this checkout/machine. The
installer refuses to run without a selection file. `tools/tools.example.yaml`
is the full tracked template; `tools/catalog.json` lists supported installers,
dependencies, and bundled components. Adding a catalog entry never selects it
on an existing machine.

```yaml
tools:
  - name: shell
    mode: configure
  - name: git
    mode: configure
  - name: tmux
  - name: kubectl
    version: "v1.37.0"
```

- Unlisted tools are ignored, including their configuration and downloads.
- `mode: manage` is the default: install if missing, reuse any existing
  installation when `version` is omitted. It does not automatically upgrade it.
- `mode: configure` applies repo configuration without installing that tool.
  Shell, Claude, and Codex support configuration only. Cursor/Grok Build can be
  reused from its app bundle or installed through Homebrew.
- `version` opts into version enforcement. Downloads, Pixi packages, Git refs,
  and Cursor extensions support it. Homebrew/apt packages and Docker Desktop
  do not; update them through their normal managers.
- Missing tools without an explicit version use the repo's existing defaults
  from `tools.env` and `pixi/pixi-global.toml`. This change does not switch every
  installer to tracking upstream latest. Docker Engine, kubectl, Helm, and kind
  also accept `version: latest`.
- Removing an entry stops management and preserves installed software, config,
  and user data. No package is automatically uninstalled.

The file uses a deliberately small YAML subset: a `tools` array with `name`
first, optional `mode` and `version` scalar fields, and comments. Keep the
example's indentation. Duplicate/unknown names, unsupported fields, and
unsupported version policies fail validation before installation. `tools: []`
selects nothing. Dependencies needed for installation must be explicit; validation identifies
missing entries. Existing Rust installations do not require selecting a new
rustup provider. A dependency can use `configure` when it is already installed.

Select add-ons separately: `tmux-resurrect`, `tmux-continuum`, `neovim-plugins`,
`cursor-neovim`, `cursor-clangd`, `cursor-go`, and `cursor-rust`. Cursor itself
is installed separately. `node` supplies Node/npm/npx for skills; `gh` supplies GitHub CLI for firstmate.
GitHub authentication is a separate manual step. `rust` includes Cargo, rust-analyzer,
rust-src, rustfmt, and Clippy; `clang-tools` includes clangd and clang-format.
The catalog lists other bundled components.

Go installs from checksum-verified official archives, with `go` and `gofmt`
linked into `~/.local/bin`. gopls is built with `go install` into the same bin
directory. Neither requires Pixi. The gopls build uses the selected Go compiler
with automatic toolchain downloads disabled; incompatible pins fail explicitly.

On macOS, CMake, Ninja, and missing compiler tools use Homebrew; existing Apple
compiler tools are reused. Pixi is optional and is not required for these tools.
On Linux, Pixi installs selected missing/pinned C/C++ and build packages into `me-<tool>` global
environments. It does not sync the full repo manifest or remove unrelated Pixi
environments. An old symlink to the repo's Pixi manifest is converted to a local
file, preserving its contents before Pixi edits it. Existing language tools from
other providers are reused unless a version is explicitly requested.

Use `ME_TOOLS_FILE=/path/to/tools.yaml` with any command to share a selection
between checkouts. `install.sh` also accepts `--tools-file /path/to/tools.yaml`.

## Installation and inventory

| Command | Behavior |
| --- | --- |
| `./install.sh` | Apply the local selection |
| `./install.sh --minimal` | Restrict selected tools to core packages, shell, Git, tmux |
| `./install.sh --only nvim` | Run one installer module, still respecting tool selection |
| `./install.sh --skip agents` | Skip a module |
| `./install.sh --no-net` | Apply selected configuration without downloads |
| `./install.sh --dry-run` | Preview changes |

`--only` and `--minimal` narrow a selection; they never add tools to it. A later
`doctor` checks the entire local selection, so intentionally filtered installs
can still report other selected tools as missing.

After a real run, `~/.config/me/state/tools.json` records observed versions,
paths, selected modes, catalog providers, and whether an installation was
pre-existing or installed by this repo. Unknown versions stay `unknown`.
Explicit version mismatches are reported as such; requested versions are never
recorded as successfully installed just because a download was attempted.
`./bin/me tools` rescans the machine instead of trusting that saved record.
Detection uses the current PATH plus known user bin and Mac app locations;
review the paths if invoking it inside an app that supplies its own tools.

Managed config and downloaded paths are also recorded in
`~/.config/me/state/managed.tsv`. Successfully run tool groups reconcile their
paths. Unselected, filtered, and incomplete groups keep their old entries,
including entries from before per-tool selection existed. Real files replaced
by config links are backed up to `~/.me-backup/`.

The installer does not bootstrap Homebrew, change your login shell, or perform
application sign-in/setup. Shell configuration is Bash; macOS zsh users need to
choose Bash separately or maintain their own zsh configuration.

### Cloud tools

When selected, the installer adds `kubectl`, `helm`, and `kind` to `~/.local/bin`.
On Linux it downloads Docker Engine and its bundled containerd from Docker and
uses `sudo` to install and enable `me-docker.service` on systemd. If you already
run packaged Docker, plan the switch before disabling `docker.service` and
`docker.socket`. The managed service starts on Docker's default socket and uses
the existing Docker configuration and data directories. Version changes restart
the daemon. Re-run the installer with a newer version to apply Docker security
updates. Linux users who need access to the socket can join the `docker` group
separately, which grants root-equivalent access.

When Docker is selected and missing, macOS uses Docker Desktop via Homebrew. Open Docker Desktop
once to finish setup before running `kind`. Docker publishes a limited set of
[older Desktop installers](https://docs.docker.com/desktop/release-notes/).

New cloud installs use default versions from `tools.env`. To enforce an update
of an existing tool, add a version to its local selection, for example:

```yaml
tools:
  - name: kubectl
    version: latest
  - name: helm
    version: "v4.3.1"
```

Then run `me plan` followed by `me install`. Linux Docker Engine also supports
explicit versions and `latest`; Docker Desktop updates through its own manager.

Select `awscli` in `tools.local.yaml` to install AWS CLI v2 through the
[official AWS install script](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html).
Run `./bin/me plan --only cloud-tools` to preview the selected cloud tools, then
`./bin/me install --only cloud-tools` to install them. AWS CLI uses its
user-local installation on macOS and Linux, with `aws` and `aws_completer`
linked into `~/.local/bin`. Linux needs `unzip` and `gpg` for the installer.
An existing `aws` is reused by default. Set `version: latest` or an exact
`2.x.y` release to request an update. AWS's script supports upgrades.

Delete unwanted cloud tool entries from `tools.local.yaml`. `--minimal` and
`--no-net` also skip their installation.

## Languages in Neovim

Terminal Neovim 0.11 or newer attaches to `gopls` when it is installed. Select
`go` and `gopls` in `tools.local.yaml` to manage them with the installer. Run
`:checkhealth vim.lsp` in Neovim to see which servers are enabled and attached.
The Go server config lives in `nvim/lsp/` and is enabled in
`nvim/lua/me/config/lsp.lua`.

The `neovim-plugins` bundle includes `lsp-openapi` for Neovim 0.11 or newer.
It uses Python 3.10 or newer to follow local `$ref` links in OpenAPI YAML.
On macOS, select `python@3.13` if your `python3` is older. Run
`./bin/me install --only packages,nvim` to install the selected runtime and
missing Neovim plugins.
See [language server keys](docs/keybindings.md#language-servers).

## Languages in Cursor

Select the language tools and their Cursor extensions to enable Go, Rust, and
C/C++ support. New installations use the repo's default toolchain versions.
`install.d/cursor.sh` installs selected extensions and merges absolute paths
into Cursor's `settings.json`, because Cursor started from the desktop does not
get the shell's PATH.

| Language | Toolchain | Language server | Cursor extension |
| --- | --- | --- | --- |
| Go | existing Go or official go.dev archive | existing gopls or `go install` | `golang.go` |
| Rust | rustup + pinned default toolchain (`install.d/rust.sh`); `rust-toolchain.toml` still honoured | rustup's `rust-analyzer` component | `rust-lang.rust-analyzer` |
| C/C++ | existing compiler; Homebrew on macOS, Pixi on Linux | existing clangd or platform provider | `vscode-clangd` |

On Linux, Rust links with the separately installed system C compiler at
`/usr/bin/cc`, set in the generated `~/.cargo/config.toml`, so the terminal and Cursor link the same way. For
clangd, configure CMake with `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`.

No debuggers yet.

## Terminal colors

`ghostty/config.ghostty` is linked to `~/.config/ghostty/config.ghostty`. It uses
Ghostty's built-in Cursor Dark theme. (nvim and the tmux status bar still use
kanagawa-dragon.) To change a color, uncomment its line in
the overrides block (every value the theme sets is listed there) and press
`ctrl+shift+,` in Ghostty to reload. `ghostty +list-themes` previews the other
built-in themes; swap the `theme =` line to use one.

After install, `me` is on `$PATH`:

```
me install    re-run the installer
me update     git pull, then reinstall
me sync       relink config only, no network
me tools      list selections and observed installations
me plan       preview selected changes
me doctor     verify the selected setup
me pins       report which pinned upstreams have moved
me edit       open this repo in nvim
me trust      list the repos Claude trusts; `me trust add [path]` adds one
me deploy     send this repo to a host over ssh (docs/remote-hosts.md)
```

## What lives where

```
install.sh          entry point; install.d/*.sh are the modules
install.d/packages.sh  OS packages (curl, git, tmux, neovim, ...)
install.d/cloud-tools.sh  kubectl, Helm, kind, and Docker
lib/common.sh       symlink/backup/logging helpers
tools.env           default versions for direct downloads
tools/catalog.json  tool catalog
tools.local.yaml    local selections (gitignored)

shell/              bashrc + bash_profile loaders (sourced, not linked); rc.d/*.sh is the real config
git/                gitconfig, global ignore, and the minimal commit editor
tmux/               tmux.conf + conf.d/{options,keys,status,nested,persist}
nvim/               lean neovim: 8 plugins, no LSP
ghostty/            terminal config: Cursor Dark colors
agents/             AGENTS.md and the per-harness wiring
rex/                Rex init.lua and keybinding reference
bin/me              the CLI
scripts/            doctor, pin checker, pre-commit secret guard
docs/               keybinding reference, migration notes
```

Two files are **not** tracked and live in `~/.config/me/`:

| File | For |
| --- | --- |
| `secrets.env` | API keys and tokens. Mode 600, sourced by `.bashrc`. |
| `local.sh` | Host-specific PATH, tool init, one-off aliases. |
| `gitconfig.local` | Git identity. |
| `tmux.local.conf` | Host-specific tmux tweaks. |

The repo is reachable from a stable path at `~/.config/me/root`, which is how
`.bashrc`, `tmux.conf` and `gitconfig` find their fragments regardless of where
the checkout actually lives.

### How the shell is hooked in

`~/.bashrc`, `~/.bash_profile` and `~/.profile` are never replaced. The installer
appends a marked block that sources `shell/bashrc` (or `shell/bash_profile`), so
a system-provided file keeps working and ours runs last:

```bash
# >>> me.dev (managed, do not edit) >>>
[ -r "$HOME/.config/me/root/shell/bashrc" ] && . "$HOME/.config/me/root/shell/bashrc"
# <<< me.dev <<<
```

Only the text between the markers is rewritten, in place. A missing file is
created holding just the block. Symlinks are never edited through. Two
exceptions keep a distro setup intact: `~/.profile` is only touched when it is
absent or already ours, and `~/.bash_profile` is not created when a foreign
`~/.profile` exists, because bash would then stop reading that profile.
An older install that symlinked these files keeps working and is left as is;
to switch, remove the link, restore the original from `~/.me-backup/`, and
re-run `me install`. `brc` reloads the config.

## Remote hosts

`me deploy <ssh-host>` puts this repo on a machine that cannot reach GitHub, and
`--rex` adds the Rex server. See [`docs/remote-hosts.md`](docs/remote-hosts.md).

## Rex

[Rex](https://www.superlogical.com/rex) is installed separately: the app on macOS,
or the server on Linux with `me deploy --rex`. `me` only links its config. Add it
to `tools.local.yaml` as `- name: rex` with `mode: configure` and `me sync` links
`rex/init.lua` and `rex/README.md` into `~/.config/rex/`, then runs
`rex config check`. It never reloads a running server: run `rex config reload`
when you want the change applied. The CLI is not always on `$PATH` (on macOS, only
inside Rex panes), so the installer also looks where each install puts it. See
[`rex/README.md`](rex/README.md) for the keybindings and the `wt` worktree command.

## Secrets

Credentials never enter this repo. `secrets.env.example` lists the variable
names; the real file is created by the installer and gitignored.

A pre-commit hook that blocks key-shaped strings ships in `scripts/pre-commit`.
Enable it with:

```bash
git config core.hooksPath scripts
```

## Keybindings

Full reference in [`docs/keybindings.md`](docs/keybindings.md). The three that
matter most:

- **tmux prefix is `C-e`.** `C-e t` new named window, `C-e T` new window at a
  chosen index, `C-e C-e` last window, `F12` hands control to a nested tmux.
  Sessions survive reboots: tmux-continuum saves every 15 minutes, `C-e C-s`
  saves now and `C-e C-r` restores.
- **neovim `J` / `K`** travel 15 lines and recentre. `C-n` toggles the file tree.
- **`git commit`** opens a plugin-free nvim (`git/editor.vim`), not the full config.

## Agents

`agents/AGENTS.md` is the single source of truth for agent behaviour. The
installer symlinks it into every harness:

| Harness | Path |
| --- | --- |
| Claude Code | `~/.claude/CLAUDE.md` (imports it) |
| Codex | `~/.codex/AGENTS.md` |
| Cursor | `~/.cursor/rules/agents.mdc` (generated) |
| Pi | `~/.pi/agent/AGENTS.md` |

Edit `agents/AGENTS.md` and run `me sync`. Never edit the copies.

### Trusted repos for Claude Code

Claude keeps workspace trust in `~/.claude.json`, an app-owned file with no
settings-file equivalent, so it cannot be linked like the rest. Instead
`agents/claude/trusted-paths` lists repo roots (one per line, `~` allowed) and
`me sync` merges them into `~/.claude.json`. Only absent entries are added; a
repo you declined in Claude stays declined, and the installer says so. If the
file does not exist yet, run `claude` once and sync again. Every install
snapshots `~/.claude.json`, so `me rollback` can restore it.

```
me trust                 list the paths and their state
me trust add [path]      add a repo (default: the current one) and apply it now
```

A worktree resolves to its main checkout, so trusting the repo covers every
worktree `wt` creates. Trusted repos run their own hooks, `env` settings and
`apiKeyHelper` without asking, so list only repos you own.

Personal preferences live in one profile per harness, layered over the default
settings that each tool rewrites itself:

| Harness | Profile | Loaded by |
| --- | --- | --- |
| Claude Code | `~/.claude/brendank.settings.json` | `cc`, `ccc`, `ccr` |
| Codex | `~/.codex/brendank.config.toml` | `cx`, `cxr` |

Third-party tooling has default versions in `tools.env`. `me pins` reports
upstream changes. To update an existing installation, request its version in
`tools.local.yaml` and rerun `me install`.

Agent tools and harness configuration are individually selected in
`tools.local.yaml`. `--minimal` and `--no-net` skip agent downloads.

| Tool | Lands in | Purpose |
| --- | --- | --- |
| [mattpocock/skills](https://github.com/mattpocock/skills) | `~/.agents/skills`, symlinked into each harness | 36 engineering skills: `/implement`, `/tdd`, `/to-spec`, `/code-review` |
| [firstmate](https://github.com/kunchenguid/firstmate) | `~/.local/share/firstmate` | Agent swarms: one first mate dispatching a crew across git worktrees. Launch with `fm`. |
| [no-mistakes](https://github.com/kunchenguid/no-mistakes) | `~/.local/bin/no-mistakes` | Validation pipeline in front of `git push`. Run `no-mistakes init` per repo. |
| [treehouse](https://github.com/kunchenguid/treehouse) | `~/.local/bin/treehouse` | Git worktree management |
| [Pi](https://github.com/earendil-works/pi) | `~/.local/share/pi/<version>`, launcher at `~/.local/bin/pi` | Minimal, extensible agent harness. Picks up `~/.agents/skills` on its own. Run `/login` inside it once. |

Two notes on how these are installed:

- `skills` writes `skills-lock.json` into the working directory, so it is run
  from `$HOME`, so the lock is global, not per-repo, and never lands in this repo.
- `no-mistakes` and `treehouse` both ship a `curl | sh` installer that always
  takes `releases/latest`, with no way to request a version, and falls back to
  `sudo` into `/usr/local/bin` when `~/.local/bin` is not already on `PATH`.
  Neither suits a pinned, unattended install on a fresh machine, so
  `install_release_binary` in `lib/common.sh` fetches the release asset directly.
  No sudo.
- Pi's own installer is interactive and installs Node first. Pi also ships a
  self-contained binary per platform, so `install_pi` unpacks that release
  instead: no Node needed. Request a version in the local selection to manage Pi updates.

## Recovery

Every real installer run saves a recovery snapshot under
`~/.config/me/rollbacks/<id>` before changing user files. It captures the
selected configuration, relevant user-installed tool paths, plugin/skill
folders, and Homebrew package inventory. Snapshots have private permissions.
Even a failed run finalizes its recovery record.

```bash
./bin/me rollback                         # list snapshots
./bin/me rollback <id>                    # preview recovery
./bin/me rollback <id> --apply            # restore affected user paths
./bin/me rollback <id> --apply --packages # also uninstall added Homebrew packages
```

Rollback restores original files, permissions, and symlink targets. New files
and tools are removed. Later user edits are moved into `later-edits-*` inside
the snapshot before restoration, so they remain recoverable. Existing software
is reused rather than upgraded unless a version is requested. Homebrew auto
updates and install-time cleanup are disabled for repo package installs.

Recovery also includes standalone copies of the recovery scripts and catalog.
If the checkout is broken, use:

```bash
python3 ~/.config/me/rollbacks/<id>/recovery/scripts/rollback.py restore <id> --apply --packages
```

This restores the recorded environment paths and added packages. Homebrew's
bootstrap itself, download/build caches, running application state, and login
sessions are retained. It is not a full macOS/Time Machine snapshot. Linux
Docker service changes outside the home directory require separate recovery.
