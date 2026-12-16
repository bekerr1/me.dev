# Native Go toolchain plus optional gopls. No Pixi and no sudo.
. "$ME_ROOT/tools.env"

install_go() {
  local version="${1#v}" os arch file tmp checksum actual root
  version="${version#go}"
  root="$HOME/.local/share/me/go/$version"
  case "$(os_name)" in
    macos) os=darwin ;;
    linux) os=linux ;;
    *) warn "Go: unsupported OS"; return 1 ;;
  esac
  case "$(uname -m)" in
    arm64|aarch64) arch=arm64 ;;
    x86_64|amd64) arch=amd64 ;;
    *) warn "Go: unsupported architecture"; return 1 ;;
  esac
  if [[ $ME_DRY_RUN == 1 ]]; then
    ok "dry run: would install Go $version from go.dev (no Pixi)"
    return 0
  fi
  if [[ ! -x $root/bin/go ]] || [[ $(GOTOOLCHAIN=local "$root/bin/go" version) != "go version go$version "* ]]; then
    file="go$version.$os-$arch.tar.gz"
    tmp=$(mktemp -d)
    if ! curl -fsSL 'https://go.dev/dl/?mode=json&include=all' -o "$tmp/releases.json"; then
      rm -rf "$tmp"; warn "Go: could not fetch release metadata"; return 1
    fi
    checksum=$(python3 - "$tmp/releases.json" "$version" "$file" <<'PY'
import json, sys
releases = json.load(open(sys.argv[1]))
for release in releases:
    if release['version'] == 'go' + sys.argv[2]:
        for artifact in release['files']:
            if artifact['filename'] == sys.argv[3] and artifact['kind'] == 'archive':
                print(artifact['sha256'])
                sys.exit(0)
sys.exit('Go: requested version/platform not published by go.dev')
PY
    ) || { rm -rf "$tmp"; return 1; }
    if ! curl -fsSL "https://go.dev/dl/$file" -o "$tmp/go.tar.gz"; then
      rm -rf "$tmp"; warn "Go: download failed"; return 1
    fi
    actual=$(shasum -a 256 "$tmp/go.tar.gz") || { rm -rf "$tmp"; return 1; }
    if [[ ${actual%% *} != "$checksum" ]] || ! tar xzf "$tmp/go.tar.gz" -C "$tmp" || [[ ! -x $tmp/go/bin/go ]]; then
      rm -rf "$tmp"; warn "Go: invalid archive or checksum"; return 1
    fi
    if [[ $(GOTOOLCHAIN=local "$tmp/go/bin/go" version) != "go version go$version "* ]]; then
      rm -rf "$tmp"; warn "Go: archive does not contain the requested version"; return 1
    fi
    # Keep an existing target as a backup until the replacement is in place.
    if [[ -e $root || -L $root ]]; then
      mkdir -p "$ME_BACKUP" && mv "$root" "$ME_BACKUP/go-$version.$(date +%Y%m%d-%H%M%S)" || { rm -rf "$tmp"; return 1; }
    fi
    mkdir -p "$(dirname "$root")" && mv "$tmp/go" "$root" || { rm -rf "$tmp"; return 1; }
    rm -rf "$tmp"
    ok "Go $version installed from go.dev"
  fi
  own "$root"
  link "$root/bin/go" "$HOME/.local/bin/go"
  link "$root/bin/gofmt" "$HOME/.local/bin/gofmt"
}

install_gopls() {
  local version="v${1#v}" go_bin tmp dest
  if [[ $ME_DRY_RUN == 1 ]]; then
    ok "dry run: would install gopls $version with go install (no Pixi)"
    return 0
  fi
  go_bin=$(tool_path go)
  [[ -n $go_bin ]] || { warn "gopls requires an installed Go toolchain"; return 1; }
  tmp=$(mktemp -d)
  # GOTOOLCHAIN=local prevents this step from downloading another Go compiler.
  if ! GOBIN="$tmp/bin" GOTOOLCHAIN=local CGO_ENABLED=0 "$go_bin" install "golang.org/x/tools/gopls@$version"; then
    rm -rf "$tmp"; warn "gopls build failed; check compatibility with the selected Go version"; return 1
  fi
  [[ -x $tmp/bin/gopls ]] || { rm -rf "$tmp"; return 1; }
  dest="$HOME/.local/bin/gopls"
  if [[ -e $dest || -L $dest ]]; then
    mkdir -p "$ME_BACKUP" && cp -Pp "$dest" "$ME_BACKUP/gopls.$(date +%Y%m%d-%H%M%S)" || { rm -rf "$tmp"; return 1; }
  fi
  mkdir -p "$(dirname "$dest")" && install -m 0755 "$tmp/bin/gopls" "$dest" || { rm -rf "$tmp"; return 1; }
  rm -rf "$tmp"
  own "$dest"
  ok "gopls $version installed with Go"
}

go_failed=0
if tool_selected go; then
  tool_group go
  if tool_install go; then
    install_go "$(tool_version go "$GO_VERSION")" || go_failed=1
  fi
fi
if tool_selected gopls; then
  tool_group gopls
  if tool_install gopls; then
    install_gopls "$(tool_version gopls "$GOPLS_VERSION")" || go_failed=1
  fi
fi
return "$go_failed"
