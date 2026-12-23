#!/usr/bin/env bash
#
# me -- one-shot development environment install.
#
#   ./install.sh                     selected tools from tools.local.yaml
#   ./install.sh --minimal           curl/git, shell, git config, tmux only (servers, ssh boxes)
#   ./install.sh --only nvim,tmux    just those modules
#   ./install.sh --skip agents
#   ./install.sh --no-net            relink config only, no downloads
#   ./install.sh --tools-file /path/to/tools.yaml
#   ./install.sh --dry-run
#
# Declarative: re-running converges the machine on what this repo describes.
# Only selected tools are installed. Deselection preserves existing software.
# Anything real that is in the way gets moved to ~/.me-backup rather than deleted.

set -euo pipefail

ME_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export ME_ROOT
. "$ME_ROOT/lib/common.sh"

MODULES=(packages cloud-tools go pixi rust shell git tmux nvim cursor ghostty agents rex)
ONLY=""
SKIP=""

usage() { awk 'NR>1 && !/^#/ {exit} NR>1 {sub(/^# ?/, ""); print}' "$0"; exit 0; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --minimal)  ME_MINIMAL=1; ONLY="packages,shell,git,tmux"; shift ;;
    --tools-file) ME_TOOLS_FILE="${2:?--tools-file needs a path}"; export ME_TOOLS_FILE; shift 2 ;;
    --only)     ONLY="${2:?--only needs a list}"; shift 2 ;;
    --skip)     SKIP="${2:?--skip needs a list}"; shift 2 ;;
    --no-net)   ME_NO_NET=1; shift ;;
    --dry-run)  ME_DRY_RUN=1; shift ;;
    -h|--help)  usage ;;
    *)          die "unknown option: $1 (try --help)" ;;
  esac
done
ME_NO_NET="${ME_NO_NET:-0}"
export ME_MINIMAL ME_DRY_RUN ME_NO_NET

command -v python3 >/dev/null 2>&1 || die "Python 3 is required for tool selection (on macOS install Command Line Tools first)"
. "$ME_ROOT/lib/tools.sh"

in_list() { case ",$2," in *",$1,"*) return 0 ;; *) return 1 ;; esac; }

selected() {
  [[ -n $ONLY ]] && { in_list "$1" "$ONLY" || return 1; }
  [[ -n $SKIP ]] && { in_list "$1" "$SKIP" && return 1; }
  return 0
}

# Check prerequisites before linking config or downloading anything. A preview
# reports them while still showing the proposed changes; --no-net needs none.
if [[ $ME_NO_NET != 1 ]]; then
  active_modules=""
  for m in "${MODULES[@]}"; do selected "$m" && active_modules="$active_modules,$m"; done
  if ! python3 "$ME_ROOT/scripts/tools.py" preflight --modules "$active_modules"; then
    [[ $ME_DRY_RUN == 1 ]] || die "resolve the missing prerequisites before installing"
  fi
fi
ME_BEFORE=$(mktemp)
python3 "$ME_ROOT/scripts/tools.py" snapshot > "$ME_BEFORE"

if [[ $ME_DRY_RUN != 1 ]]; then
  ME_ROLLBACK_ID="${ME_ROLLBACK_ID:-$(python3 "$ME_ROOT/scripts/rollback.py" create)}"
  [[ -n $ME_ROLLBACK_ID ]] || die "could not create recovery snapshot"
  export ME_ROLLBACK_ID
  info "recovery snapshot: $ME_ROLLBACK_ID"
fi
finish_install() {
  local status=$?
  set +e
  rm -f "$ME_BEFORE"
  if [[ $ME_DRY_RUN != 1 && -n ${ME_ROLLBACK_ID:-} ]]; then
    python3 "$ME_ROOT/scripts/rollback.py" finish "$ME_ROLLBACK_ID" || status=1
    printf '\nRecovery preview: %s/bin/me rollback %s\n' "$ME_ROOT" "$ME_ROLLBACK_ID"
  fi
  exit "$status"
}
trap finish_install EXIT

log "me -- $(os_name), $(prettify "$ME_ROOT")"
[[ $ME_DRY_RUN == 1 ]] && info "dry run: nothing will be written"

# Every consumer (tmux.conf, .bashrc, gitconfig) refers to the repo through this
# one stable path, so the checkout can live anywhere.
run mkdir -p "$ME_STATE"
link "$ME_ROOT" "$ME_STATE/root"
FULL=(core)   # groups that ran in full, so their stale entries can be pruned

ME_ERRORS=0
for m in "${MODULES[@]}"; do
  selected "$m" || { skip "module $m (filtered out)"; continue; }
  script="$ME_ROOT/install.d/$m.sh"
  [[ -r $script ]] || die "missing module: $script"
  log "$m"
  ME_TOOL_GROUP="tool/$m"; ME_GROUP="$ME_TOOL_GROUP"; ME_ENTERED=(); ME_PARTIALS=()
  # A module ending in a false-y test (`have foo && ...`) would otherwise abort
  # the whole install under `set -e`. Modules signal real failures with die().
  # A module that returns non-zero keeps all of its old entries: an incomplete
  # run is no evidence that anything was removed.
  # shellcheck disable=SC1090
  . "$script" || { warn "$m returned an error; not pruning its entries"; ME_ERRORS=$((ME_ERRORS + 1)); continue; }
  partials=",$(IFS=,; echo "${ME_PARTIALS[*]-}"),"
  for g in ${ME_ENTERED[@]+"${ME_ENTERED[@]}"}; do
    in_list "$g" "$partials" || FULL+=("$g")
  done
done

# Only groups actually entered are reconciled. Deselection stops management;
# previous paths (including entries from the legacy installer) are retained.

log "reconcile"
reconcile "${FULL[@]}"
if [[ $ME_DRY_RUN != 1 ]]; then
  python3 "$ME_ROOT/scripts/tools.py" record --before "$ME_BEFORE" --attempts "$ME_TOOL_ATTEMPTS" || ME_ERRORS=$((ME_ERRORS + 1))
fi

log "done"
if [[ $ME_DRY_RUN == 1 ]]; then
  info "dry run: $ME_CHANGES change(s) would be made, $ME_WARNINGS warning(s)"
elif [[ $ME_CHANGES -eq 0 ]]; then
  info "already up to date ($ME_WARNINGS warning(s))"
else
  info "$ME_CHANGES change(s), $ME_WARNINGS warning(s)"
fi
if tool_selected shell && [[ ! -f "$ME_STATE/secrets.env" ]]; then
  warn "no $(prettify "$ME_STATE/secrets.env") yet -- copy secrets.env.example and fill it in"
fi
printf '\nRestart your shell, or: %sexec bash -l%s\n' "$_c_grn" "$_c_reset"

if [[ $ME_ERRORS -gt 0 ]]; then
  warn "$ME_ERRORS installation/verification step(s) failed; see the inventory and messages above"
  exit 1
fi
