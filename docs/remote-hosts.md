# Setting up a remote host

For a Linux machine you reach over ssh, including one that cannot reach GitHub.
`me deploy` sends this repo and, optionally, the Rex server from your laptop. The
host needs only `git` and `python3`. The starter selection needs no sudo.

This repo is public. Keep real hostnames, proxy addresses and company-specific
steps in `~/.config/me/remote-notes.md`, which is not tracked.

## 1. Make plain ssh work

`me deploy` and the Rex app both run your own `ssh`, so any proxy belongs in
`~/.ssh/config`. For Teleport, let `tsh` write the entry, once per proxy:

```bash
tsh config --proxy=PROXY >> ~/.ssh/config
ssh USER@HOST.PROXY uname -sm
```

## 2. Send the repo

```bash
me deploy USER@HOST.PROXY --rex             # shows the plan, changes no dotfiles
me deploy USER@HOST.PROXY --rex --install   # applies it
```

The first run clones into `~/dev/me.dev` and copies `tools/tools.remote.yaml` to
`tools.local.yaml`. It selects `shell`, `claude` and `rex`, config only. Edit
that copy on the host to change what it gets; later deploys keep it.

Before `--install`, check the plan for `backed up existing`. It means the host
has its own file, such as `~/.claude/CLAUDE.md`, that would move to `~/.me-backup/`.

Run the same command again to update. It sends the committed `main` branch only,
pushed or not. If the host's checkout has its own commits or is on another
branch, it stops and changes nothing there.

`--rex` downloads the current stable Rex on your laptop, checks it against the
published SHA-256, and installs it to `~/.local/bin`. It starts the server if
none is running. It never restarts one, because that ends its sessions.

## 3. Connect the Rex app

In Rex for Mac, choose **Add Remote Host…** and enter `ssh://USER@HOST.PROXY`.
Hosts added with `rex hosts add` may not show up in the app.

| Keys | Action |
| --- | --- |
| `Option-Cmd-N` | New session on a host |
| `Cmd-K` | Switch session |
| `Cmd-R` | Refresh sessions |

`rex new` creates a session but does not open it in the app.

- **Config is per server.** The host's Rex server reads the host's
  `~/.config/rex/init.lua`. Run `rex config reload` on the host after a change;
  it is refused over a remote connection.
- **Code tabs and git review need Neovim** on the host, and review needs its
  plugins, which come from GitHub.
- **Sessions survive a disconnect but not a reboot.** `rex server install` starts
  the server at boot, but needs a systemd user session, which some ssh proxies
  do not provide.
- **The host can reach back.** `rex open` on the host opens URLs and files on
  your Mac. Consider that before running unattended agents there.

## 4. Finish on the host

- Sign in to `claude`, then check `/status`.
- Fill in `~/.config/me/secrets.env` only if the host's policy allows keys on disk.
- Run `me doctor`.

## Troubleshooting

| Symptom | Cause |
| --- | --- |
| `git clone` from GitHub returns 503 | The network blocks it. Use `me deploy`, not a tunnel. |
| `cannot use HOST` | ssh failed (an expired proxy login?), or `git` or `python3` is missing. |
| `cc` runs plain `claude` | `claude` is not in `tools.local.yaml`, so its profile is not linked. |
| `Ctrl-e` keys do nothing in a remote session | `rex` is not selected there, or its server needs `rex config reload`. |
