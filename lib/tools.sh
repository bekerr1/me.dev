# Selection helpers. Sourced after common.sh; compatible with Bash 3.2.
ME_TOOLS_FILE="${ME_TOOLS_FILE:-$ME_ROOT/tools.local.yaml}"
export ME_TOOLS_FILE ME_STATE
ME_TOOL_ATTEMPTS=""

# Include known user bin locations during the install, not only next login.
for tool_bin in /usr/local/bin /opt/homebrew/bin "$HOME/.cargo/bin" "$HOME/.pixi/bin" "$HOME/.local/bin"; do
  case ":$PATH:" in *":$tool_bin:"*) ;; *) PATH="$tool_bin:$PATH" ;; esac
done
export PATH
ME_TOOL_SELECTION="$(python3 "$ME_ROOT/scripts/tools.py" selection)" || die "invalid tool selection"

# Read fields without eval or sourcing machine-local YAML as shell code.
tool_field() {
  printf '%s\n' "$ME_TOOL_SELECTION" | awk -F '\t' -v name="$1" -v col="$2" '$1 == name {print $col; exit}'
}
tool_selected() { [[ -n $(tool_field "$1" 2) ]]; }
tool_mode() { tool_field "$1" 2; }
tool_version() {
  local version; version=$(tool_field "$1" 3)
  if [[ -n $version && $version != - ]]; then printf '%s\n' "$version"; else printf '%s\n' "$2"; fi
}
tool_path() {
  local cmd path
  if [[ $1 == node ]] && { ! command -v npm >/dev/null 2>&1 || ! command -v npx >/dev/null 2>&1; }; then return 0; fi
  cmd=$(tool_field "$1" 4)
  if [[ -n $cmd && $cmd != - ]] && have "$cmd"; then
    command -v "$cmd"
    return 0
  fi
  path=$(tool_field "$1" 5)
  [[ -n $path && $path != - ]] && printf '%s\n' "$path"
  return 0
}
tool_group() {
  ME_TOOL_GROUP="tool/$1"
  ME_GROUP="$ME_TOOL_GROUP"
  ME_ENTERED+=("$ME_GROUP")
}
# With no requested version, preserve any existing installation. A pin opts in
# to version management. --no-net and configure never run install adapters.
tool_install() {
  local name="$1" version
  if ! tool_selected "$name"; then return 1; fi
  if [[ $(tool_mode "$name") != manage ]]; then
    partial "$name: configuration only"
    return 1
  fi
  if [[ $ME_NO_NET == 1 ]]; then
    partial "$name: not installing (--no-net)"
    return 1
  fi
  version=$(tool_field "$name" 3)
  if [[ $name != neovim-plugins && $version == - && -n $(tool_path "$name") ]]; then
    partial "$name: reusing $(tool_path "$name")"
    return 1
  fi
  ME_TOOL_ATTEMPTS="$ME_TOOL_ATTEMPTS,$name"
  return 0
}
