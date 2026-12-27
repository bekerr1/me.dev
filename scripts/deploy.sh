#!/usr/bin/env bash
#
# me deploy -- put this repo on another machine over ssh.
#
#   me deploy <ssh-host> [--rex] [--install]
#
# For hosts that cannot reach GitHub. Sends the committed main branch as a git
# bundle, clones or fast-forwards the checkout there, and shows the plan.
#
#   --rex      also install or update the Rex server (Linux, no sudo)
#   --install  apply the selection instead of only showing the plan
#
# <ssh-host> is anything `ssh` accepts, so ~/.ssh/config handles the proxying.

set -euo pipefail
ME_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$ME_ROOT/lib/common.sh"

usage() { sed -n '3,13p' "$0" | sed -e 's/^# //' -e 's/^#$//' >&2; exit "${1:-2}"; }

host="" rex=0 install=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --rex)     rex=1; shift ;;
    --install) install=1; shift ;;
    -h|--help) usage 0 ;;
    -*)        usage ;;
    *)         [[ -z $host ]] || usage; host="$1"; shift ;;
  esac
done
[[ -n $host ]] || usage

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# Install the current stable Rex release into ~/.local/bin on the host. The
# archive is downloaded and verified here, because the host may have no route to it.
deploy_rex() {
  local arch listing="$tmp/rex.json" archive="$tmp/rex.tar.gz" release version url sha current running
  case "$platform" in
    "Linux x86_64")                arch=amd64 ;;
    "Linux aarch64"|"Linux arm64") arch=arm64 ;;
    *) die "--rex supports Linux on x86_64 and arm64, not $platform" ;;
  esac

  curl -fsSL "https://blob.superlogical.com/api/releases/rex/stable" -o "$listing" || die "could not read the Rex release list"
  release="$(python3 -c '
import json, sys
data = json.load(open(sys.argv[1]))
item = next(a for a in data["artifacts"] if a["filename"] == sys.argv[2])
if not item["downloadUrl"].startswith("https://"):
    sys.exit("refusing a download URL that is not https")
print(data["version"], item["downloadUrl"], item["sha256"])
' "$listing" "rex-linux-$arch.tar.gz")" || die "could not find a Rex release for linux/$arch"
  read -r version url sha <<< "$release"

  current="$(ssh "$host" '~/.local/bin/rex version 2>/dev/null' </dev/null | awk '$1 == "rex" { print $2; exit }' || true)"
  if [[ $current == "$version" ]]; then
    skip "rex $version already installed"
  else
    curl -fsSL "$url" -o "$archive" || die "could not download Rex $version"
    python3 - "$archive" "$sha" <<'PY' || die "Rex $version does not match its published checksum; nothing was sent"
import hashlib, sys
sys.exit(hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest() != sys.argv[2])
PY
    # Run the new binary once before replacing anything.
    ssh "$host" 'set -e
      d=$(mktemp -d "$HOME/.rex-install.XXXXXX"); trap "rm -rf \"$d\"" EXIT
      tar xzf - -C "$d"
      "$d/rex" version >/dev/null
      mkdir -p "$HOME/.local/bin"
      for f in "$d"/rex "$d"/rex-net-*; do
        if [ -f "$f" ]; then install -m 0755 "$f" "$HOME/.local/bin/"; fi
      done
      ln -sf rex "$HOME/.local/bin/rex-open"' < "$archive" || die "Rex $version was not installed on $host"
    ok "rex $version installed"
  fi

  # Stopping a server ends its sessions, so a running one is never restarted here.
  running="$(ssh "$host" '~/.local/bin/rex --autostart=false server status 2>/dev/null' </dev/null | awk '$1 == "version:" { print $2; exit }' || true)"
  if [[ -z $running ]]; then
    ssh "$host" '~/.local/bin/rex server start >/dev/null 2>&1' </dev/null || die "the Rex server did not start; run on the host: rex server start"
    ok "rex server started"
  elif [[ $running != "$version" ]]; then
    warn "the Rex server still runs $running; 'rex server stop' then 'rex server start' updates it, and ends its sessions"
  else
    skip "rex server already running"
  fi
}

# Run `me` from the host's checkout, wherever that is.
remote_me() {
  ssh ${2:+"$2"} "$host" 'PATH="$HOME/.local/bin:$PATH"; export PATH
    root=$(readlink "$HOME/.config/me/root" 2>/dev/null); [ -x "$root/bin/me" ] || root="$HOME/dev/me.dev"
    "$root/bin/me" '"$1"
}

log "deploy to $host"
platform="$(ssh "$host" 'command -v git >/dev/null && command -v python3 >/dev/null && uname -sm' </dev/null | tail -1)" \
  || die "cannot use $host: ssh failed, or git or python3 is missing there"

[[ $rex == 0 ]] || deploy_rex

git -C "$ME_ROOT" diff --quiet HEAD -- || info "uncommitted changes are not sent, only the main branch"
git -C "$ME_ROOT" bundle create "$tmp/me.dev.bundle" main 2>/dev/null || die "could not bundle the main branch"
# The bundle stays on the host: it is the clone's origin, so `me update` works there.
ssh "$host" 'cat > "$HOME/me.dev.bundle.new" && mv "$HOME/me.dev.bundle.new" "$HOME/me.dev.bundle"' < "$tmp/me.dev.bundle" \
  || die "could not copy the bundle to $host"

ssh "$host" bash -s <<'REMOTE' || die "the checkout on $host was not updated"
set -euo pipefail
bundle="$HOME/me.dev.bundle"
root="$(readlink "$HOME/.config/me/root" 2>/dev/null || true)"
[[ -n $root && -e $root/.git ]] || root="$HOME/dev/me.dev"
if [[ ! -e $root ]]; then
  mkdir -p "$(dirname "$root")"
  git clone -q -b main "$bundle" "$root"
else
  branch="$(git -C "$root" symbolic-ref --quiet --short HEAD || true)"
  [[ $branch == main ]] || { printf '%s is on %s, not main\n' "$root" "${branch:-a detached commit}" >&2; exit 1; }
  # Pull by remote name when the bundle is origin, so origin/main moves too.
  source="$bundle"
  [[ "$(git -C "$root" remote get-url origin 2>/dev/null || true)" != "$bundle" ]] || source=origin
  git -C "$root" pull -q --ff-only "$source" main
fi
if [[ ! -f $root/tools.local.yaml ]]; then
  cp "$root/tools/tools.remote.yaml" "$root/tools.local.yaml"
  printf '  new selection: %s\n' "$root/tools.local.yaml"
fi
printf '  %s is at %s\n' "$root" "$(git -C "$root" log -1 --format='%h %s')"
REMOTE

if [[ $install == 1 ]]; then
  # A terminal lets sudo ask for a password if the selection needs packages.
  if [[ -t 0 ]]; then remote_me install -t; else remote_me install; fi
else
  remote_me plan </dev/null
  printf '\nTo apply it: me deploy %s --install\n' "$host"
fi
if [[ $rex == 1 ]]; then
  printf 'To connect from the Rex app: Add Remote Host, then ssh://%s\n' "$host"
fi
