tool_selected shell || return 0
tool_group shell

# Shell: hook our config into the bash startup files without replacing them.
#
# The system may ship its own ~/.bashrc (or a profile we know nothing about), so
# each file gets a marked block at the end that sources ours. Anything already in
# the file runs first and ours runs last. See managed_block in lib/common.sh.

_stable="${ME_STATE/#$HOME/\$HOME}/root/shell"

managed_block "$HOME/.bashrc" <<BLOCK
[ -r "$_stable/bashrc" ] && . "$_stable/bashrc"
BLOCK

# Login shells. macOS has no default ~/.bash_profile, but on Debian and Ubuntu a
# distro ~/.profile already loads ~/.bashrc, and creating ~/.bash_profile would
# make bash stop reading it. So only create it when no foreign ~/.profile exists.
if [[ -e $HOME/.bash_profile ]] || ! { [[ -e $HOME/.profile ]] && ! has_block "$HOME/.profile"; }; then
  managed_block "$HOME/.bash_profile" <<BLOCK
[ -n "\$BASH_VERSION" ] && [ -r "$_stable/bash_profile" ] && . "$_stable/bash_profile"
BLOCK
fi

# ~/.profile is only touched when it is absent or already ours. A distro-managed
# one is left alone.
if [[ ! -e $HOME/.profile ]] || has_block "$HOME/.profile"; then
  managed_block "$HOME/.profile" <<BLOCK
[ -n "\$BASH_VERSION" ] && [ -r "$_stable/bash_profile" ] && . "$_stable/bash_profile"
BLOCK
fi
unset _stable

# secrets.env: real credentials, never tracked, readable only by the owner.
if [[ ! -f "$ME_STATE/secrets.env" ]]; then
  run cp "$ME_ROOT/shell/secrets.env.example" "$ME_STATE/secrets.env"
  run chmod 600 "$ME_STATE/secrets.env"
  ok "created $(prettify "$ME_STATE/secrets.env") from the example"
else
  run chmod 600 "$ME_STATE/secrets.env"
  skip "$(prettify "$ME_STATE/secrets.env") exists"
fi

# local.sh: host-specific PATH entries, conda/rbenv init, one-off aliases.
if [[ ! -f "$ME_STATE/local.sh" ]]; then
  write_if_changed "$ME_STATE/local.sh" <<'LOCAL'
# Machine-local shell config. Not tracked by git.
# Anything here that turns out to be useful everywhere belongs in the repo.
LOCAL
else
  skip "$(prettify "$ME_STATE/local.sh") exists"
fi
