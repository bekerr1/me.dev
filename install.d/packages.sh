# Install only selected system tools. Existing commands/apps satisfy selection.
system_specs=(curl git tmux neovim:nvim ripgrep:rg fzf ghostty node:npx gh cursor)
[[ $(os_name) != macos ]] || system_specs+=(cmake ninja gcc llvm:clangd qlmarkdown python@3.13:python3.13)
for spec in "${system_specs[@]}"; do
  name="${spec%%:*}"
  [[ $name != llvm ]] || name=clang-tools
  tool_selected "$name" || continue
  if [[ $ME_MINIMAL == 1 ]]; then
    case "$name" in curl|git|tmux) ;; *) continue ;; esac
  fi
  tool_group "$name"
  tool_install "$name" && pkg_install "$spec"
done
if [[ $(os_name) == linux ]] && tool_selected ghostty && have ghostty; then
  tool_group ghostty
  generate "$HOME/.config/xdg-terminals.list" <<< com.mitchellh.ghostty.desktop
fi
return 0
