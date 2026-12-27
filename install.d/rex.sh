tool_selected rex || return 0
tool_group rex

# Rex: link its config. Rex itself is installed separately: the app on macOS, the
# server on Linux (`me deploy --rex`). Its CLI may not be on PATH (on macOS it is
# only there inside Rex panes), so fall back to where each install puts it.
# Nothing is reloaded here; run `rex config reload` to apply a change.

rex_cli="$(command -v rex || true)"
if [[ -z $rex_cli ]]; then
  for rex_cli in "$HOME/.local/bin/rex" \
    "$HOME/Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/Rex Server.app/Contents/MacOS/rex" ""; do
    [[ ! -x $rex_cli ]] || break
  done
fi
[[ -n $rex_cli ]] || warn "Rex is not installed; the config will be linked anyway"

rex_config="${XDG_CONFIG_HOME:-$HOME/.config}/rex"
link "$ME_ROOT/rex/init.lua" "$rex_config/init.lua"
link "$ME_ROOT/rex/README.md" "$rex_config/README.md"

if [[ -n $rex_cli && $ME_DRY_RUN != 1 ]]; then
  if "$rex_cli" --autostart=false config check >/dev/null 2>&1; then
    info "rex config loads cleanly; run: rex config reload"
  else
    warn "rex config check failed; run it to see why"
  fi
fi
