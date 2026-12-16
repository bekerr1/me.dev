# Pixi and individually selected global packages. The repo manifest supplies
# default package versions; it is never linked or globally synced on new installs.

# shellcheck disable=SC1091
. "$ME_ROOT/tools.env"

tool_selected pixi || return 0
tool_group pixi
PIXI_VERSION=$(tool_version pixi "$PIXI_VERSION")
pixi_bin=$(tool_path pixi)
pixi_bin="${pixi_bin:-$HOME/.pixi/bin/pixi}"

if tool_install pixi; then
  own "$HOME/.pixi/bin/pixi"
  pixi_bin="$HOME/.pixi/bin/pixi"
  if [[ -x $pixi_bin ]] && [[ "$("$pixi_bin" --version 2>/dev/null)" == "pixi ${PIXI_VERSION#v}" ]]; then
    skip "pixi $PIXI_VERSION"
  elif [[ $ME_DRY_RUN == 1 ]]; then
    ok "dry run: would install pixi $PIXI_VERSION"
  else
    case "$(os_name)-$(uname -m)" in
      linux-x86_64)               target=x86_64-unknown-linux-musl ;;
      linux-aarch64|linux-arm64)  target=aarch64-unknown-linux-musl ;;
      macos-x86_64)               target=x86_64-apple-darwin ;;
      macos-arm64)                target=aarch64-apple-darwin ;;
      *) warn "pixi: unsupported platform $(os_name)-$(uname -m)"; return 0 ;;
    esac
    url="https://github.com/prefix-dev/pixi/releases/download/$PIXI_VERSION/pixi-$target.tar.gz"
    tmp=$(mktemp -d)
    if curl -fsSL "$url" | tar xz -C "$tmp" && [[ -x $tmp/pixi ]]; then
      mkdir -p "$(dirname "$pixi_bin")"
      install -m 0755 "$tmp/pixi" "$pixi_bin"
      ok "pixi $PIXI_VERSION -> $(prettify "$pixi_bin")"
    else
      warn "pixi: could not fetch $url"
    fi
    rm -rf "$tmp"
  fi
fi

# Install selected packages into dedicated environments. Never global sync:
# that would remove tools not selected here or install the entire repo list.
for name in clang-tools cmake ninja gcc; do
  tool_selected "$name" || continue
  tool_group "$name"
  tool_install "$name" || continue
  version=$(python3 "$ME_ROOT/scripts/tools.py" default-version "$name")
  version=$(tool_version "$name" "$version")
  packages=("$name==$version")
  case "$name" in
    clang-tools) exposed=(--expose clangd --expose clang-format); packages+=("clang==$version") ;;
    cmake) exposed=(--expose cmake --expose ctest) ;;
    gcc) exposed=(--expose gcc --expose cc=gcc) ;;
    *) exposed=(--expose "$name") ;;
  esac
  if [[ $ME_DRY_RUN == 1 ]]; then
    ok "dry run: would install $name $version via pixi (environment me-$name)"
    continue
  fi
  if [[ ! -x $pixi_bin ]]; then
    warn "$name: pixi unavailable"
    continue
  fi
  # Older installs linked a shared repo manifest. Detach it before allowing
  # pixi to edit the machine's manifest, preserving its existing environments.
  manifest="$HOME/.pixi/manifests/pixi-global.toml"
  if [[ -L $manifest ]]; then
    tmp=$(mktemp)
    cp -L "$manifest" "$tmp" || return 1
    rm "$manifest"
    mkdir -p "$(dirname "$manifest")"
    mv "$tmp" "$manifest"
  fi
  if "$pixi_bin" global install --environment "me-$name" "${exposed[@]}" "${packages[@]}"; then
    ok "$name $version installed with pixi"
  else
    warn "$name: pixi installation failed"
    partial
  fi
done
return 0
