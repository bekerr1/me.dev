# Coding agents. The harnesses are the primary interface now, so these get real
# estate that the old cloud-vendor aliases used to occupy.

alias cc='claude'
alias ccc='claude --continue'
alias ccr='claude --resume'
if [[ -r "$HOME/.claude/brendank.settings.json" ]]; then
  # Managed settings can override the profile's model and effort, so pass them as flags.
  _cc='claude --settings ~/.claude/brendank.settings.json --model opus --effort high'
  alias cc="$_cc"
  alias ccc="$_cc --continue"
  alias ccr="$_cc --resume"
  unset _cc
fi
alias cx='codex'
alias cxr='codex resume --last'
if [[ -r "${CODEX_HOME:-$HOME/.codex}/brendank.config.toml" ]]; then
  alias cx='codex --profile brendank'
  alias cxr='codex --profile brendank resume --last'
fi

# Every harness reads the same instruction file. See agents/AGENTS.md.
export ME_AGENTS_FILE="$HOME/.config/me/AGENTS.md"

# Open the shared agent instructions.
agents() { nvim "$ME_AGENTS_FILE"; }

# fm -- launch Firstmate with Codex by default.
# Set FIRSTMATE_HARNESS to choose a different harness.
fm() {
  local dir="${FIRSTMATE_HOME:-$HOME/.local/share/firstmate}"
  if [ ! -d "$dir" ]; then
    printf 'firstmate is not installed. Run: me install\n' >&2
    return 1
  fi
  ( cd "$dir" && "${FIRSTMATE_HARNESS:-codex}" "$@" )
}
