# Harness configuration is selected separately from third-party agent tools.
. "$ME_ROOT/tools.env"
for harness in claude codex pi cursor; do
  tool_selected "$harness" || continue
  tool_group "$harness"
  link "$ME_ROOT/agents/AGENTS.md" "$ME_STATE/AGENTS.md"
  case "$harness" in
    codex)
      link "$ME_ROOT/agents/AGENTS.md" "$HOME/.codex/AGENTS.md"
      link "$ME_ROOT/agents/codex/brendank.config.toml" "$HOME/.codex/brendank.config.toml"
      ;;
    claude)
      link "$ME_ROOT/agents/claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"
      link "$ME_ROOT/agents/claude/brendank.settings.json" "$HOME/.claude/brendank.settings.json"
      # Trust lives in ~/.claude.json, which cannot be linked; merge the tracked list into it.
      trust_args=(apply); [[ $ME_DRY_RUN == 1 ]] && trust_args+=(--dry-run)
      python3 "$ME_ROOT/scripts/claude_trust.py" "${trust_args[@]}" || { warn "Claude trust was not updated"; partial; }
      ;;
    pi) link "$ME_ROOT/agents/AGENTS.md" "$HOME/.pi/agent/AGENTS.md" ;;
    cursor)
      generate "$HOME/.cursor/rules/agents.mdc" < <(cat "$ME_ROOT/agents/cursor/frontmatter.mdc" "$ME_ROOT/agents/AGENTS.md")
      ;;
  esac
done

for name in skills firstmate no-mistakes treehouse pi; do
  tool_selected "$name" || continue
  tool_group "$name"
  tool_install "$name" || continue
  case "$name" in
    skills)
      version=$(tool_version skills "$SKILLS_NPM_VERSION")
      if ! have npx; then
        warn "skills requires Node/npm/npx; install them separately"
        partial
      elif [[ $ME_DRY_RUN == 1 ]]; then
        ok "dry run: would install skills via skills@$version"
      else
        skill_agents=()
        for harness in codex cursor pi claude; do
          tool_selected "$harness" && skill_agents+=("$harness")
        done
        [[ ${#skill_agents[@]} -gt 0 ]] || { warn "skills: select at least one target harness"; partial; continue; }
        if (cd "$HOME" && npx --yes "skills@$version" add "$SKILLS_SOURCE" --global --yes --agent "${skill_agents[@]}" </dev/null); then
        mkdir -p "$ME_STATE/state"
        printf '%s\n' "$SKILLS_SOURCE skills@$version" > "$ME_STATE/state/skills"
        ok "skills installed"
      else
        warn "skills installation failed"; partial
        fi
      fi
      ;;
    firstmate)
      clone_pinned firstmate "$FIRSTMATE_REPO" "$(tool_version firstmate "$FIRSTMATE_REF")" "$FIRSTMATE_HOME"
      have gh || warn "firstmate needs an authenticated gh (installed separately)"
      ;;
    no-mistakes) install_release_binary "$name" kunchenguid/no-mistakes "$(tool_version "$name" "$NO_MISTAKES_VERSION")" ;;
    treehouse) install_release_binary "$name" kunchenguid/treehouse "$(tool_version "$name" "$TREEHOUSE_VERSION")" ;;
    pi) install_pi "$(tool_version pi "$PI_VERSION")" ;;
  esac
done
return 0
