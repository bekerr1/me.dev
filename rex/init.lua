-- Bindings are documented in README.md. Update both files together.

-- Pane focus: Ctrl-e, then h/j/k/l.
rex.bind("ctrl+e>h", "pane.focus", { direction = "left" })
rex.bind("ctrl+e>j", "pane.focus", { direction = "down" })
rex.bind("ctrl+e>k", "pane.focus", { direction = "up" })
rex.bind("ctrl+e>l", "pane.focus", { direction = "right" })

-- Pane movement: Ctrl-e, then H/J/K/L.
rex.bind("ctrl+e>shift+h", "pane.move", { direction = "left" })
rex.bind("ctrl+e>shift+j", "pane.move", { direction = "down" })
rex.bind("ctrl+e>shift+k", "pane.move", { direction = "up" })
rex.bind("ctrl+e>shift+l", "pane.move", { direction = "right" })

-- Switch tabs in the current session.
rex.bind("ctrl+e>n", "client.tab.next")
rex.bind("ctrl+e>p", "client.tab.previous")
for index = 1, 9 do
  rex.bind("ctrl+e>" .. index, "client.tab.goto", { index = index })
end

-- Ctrl-e w enters resize mode. Repeat the arrows until Escape.
rex.mode("resize", { exclusive = true })
rex.bind("ctrl+e>w", "client.mode.enter", { name = "resize" })
rex.bind("resize/left", "pane.resize", { direction = "left" })
rex.bind("resize/down", "pane.resize", { direction = "down" })
rex.bind("resize/up", "pane.resize", { direction = "up" })
rex.bind("resize/right", "pane.resize", { direction = "right" })
rex.bind("resize/escape", "client.mode.exit")

rex.action{
  name = "review_git_changes",
  title = "Review Git Changes",
  run = function(ctx)
    if not ctx.block_id then error("Open review from a terminal pane", 0) end
    if ctx.server then error("Review requires a worktree on this Rex server", 0) end

    local process, process_err = rex.block.call("com.superlogical.terminal", "process", {})
    if not process then error(process_err, 0) end
    local cwd = process.foreground and process.foreground.cwd
    if not cwd or cwd == "" then error("Could not read the terminal's working directory", 0) end

    local git, err = rex.exec(
      { "git", "rev-parse", "--show-toplevel" },
      { cwd = cwd }
    )
    if not git then error(err, 0) end
    if not git.ok then error(git.stderr, 0) end

    local window, open_err = rex.session.new_window{
      window_label = "Review",
      focus = true,
      layout = rex.layout.block{
        flavor = "com.superlogical.terminal.shell",
        options = {
          cwd = git.stdout:gsub("\r?\n$", ""),
          shell = "none",
          command = { "sh", "-c", [[
            # Rex's app environment may not include Homebrew.
            export PATH="$PATH:/opt/homebrew/bin"
            exec nvim -R -n \
              '+nnoremap <C-p> <Cmd>Telescope resume<CR>' \
              '+Telescope git_status'
          ]] },
        },
      },
    }
    if not window then error(open_err, 0) end

    if ctx.origin == "key" or ctx.origin == "palette" then
      rex.client.queue("session.select", {
        session_id = ctx.session_id,
        window_id = window.window_id,
      })
    end
    return { window_id = window.window_id, block_ids = window.block_ids }
  end,
}
rex.bind("ctrl+e>d", "review_git_changes")

-- Send a literal Ctrl-e to the terminal.
rex.bind("ctrl+e>e", "pane.send_key", { key = "ctrl+e" })
