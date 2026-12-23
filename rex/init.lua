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

rex.action{
  name = "last_used_tab",
  title = "Go to Last Used Tab",
  run = function(ctx)
    if not ctx.session_id or not ctx.block_id then return end
    local current, describe_err = rex.call("session.describe_block", {
      session_id = ctx.session_id,
      block_id = ctx.block_id,
    })
    if not current then error(describe_err, 0) end
    if not current.block.window_id then return end

    local target, history_err = rex.call("focus_history.reverse", {
      not_window_id = current.block.window_id,
    })
    if not target then error(history_err, 0) end
    if target.reversed and (ctx.origin == "key" or ctx.origin == "palette") then
      rex.client.queue("session.select", { session_id = target.session_id, window_id = target.window_id })
    end
    return target
  end,
}
rex.bind("ctrl+e>ctrl+e", "last_used_tab")

local function is_waiting(block)
  if block.creator_name ~= "com.superlogical.terminal" then return false end
  local activity = rex.block.call(block.creator_name, "program_status", { block_id = block.block_id })
  for _, record in ipairs(activity and activity.records or {}) do
    if record.state == "blocked" then return true end
  end
  return false
end

rex.action{
  name = "focus_waiting_pane",
  title = "Go to Next Waiting Pane",
  run = function(ctx)
    local view, err = rex.session.view{}
    if not view then error(err, 0) end

    local waiting, current = {}, 0
    for index, tab in ipairs(view.windows) do
      for _, layer in ipairs(tab.layers) do
        for _, block in ipairs(layer.blocks or {}) do
          if is_waiting(block) then
            waiting[#waiting + 1] = { block_id = block.block_id, window_id = tab.window_id, index = index }
            if block.block_id == ctx.block_id then current = #waiting end
          end
        end
      end
    end

    if #waiting == 0 then return end
    local target = waiting[current % #waiting + 1]
    if target.block_id == ctx.block_id then return end

    local _, focus_err = rex.session.focus_block{ block_id = target.block_id }
    if focus_err then error(focus_err, 0) end
    if target.window_id ~= view.active_window_id and (ctx.origin == "key" or ctx.origin == "palette") then
      rex.client.queue("client.tab.goto", { index = target.index })
    end
  end,
}
rex.bind("ctrl+e>a", "focus_waiting_pane")

-- Ctrl-e w enters resize mode. Repeat the arrows until Escape.
rex.mode("resize", { exclusive = true })
rex.bind("ctrl+e>w", "client.mode.enter", { name = "resize" })
rex.bind("resize/left", "pane.resize", { direction = "left" })
rex.bind("resize/down", "pane.resize", { direction = "down" })
rex.bind("resize/up", "pane.resize", { direction = "up" })
rex.bind("resize/right", "pane.resize", { direction = "right" })
rex.bind("resize/escape", "client.mode.exit")

local function terminal_cwd()
  local terminal = "com.superlogical.terminal"
  local process, err = rex.block.call(terminal, "process", {})
  local cwd = process and process.foreground and process.foreground.cwd
  if cwd and cwd ~= "" then return cwd end

  local reported = rex.block.call(terminal, "pwd", {})
  local pwd = reported and reported.pwd
  if pwd then
    if pwd:sub(1, 1) == "/" then return pwd end
    local path = pwd:match("^file://[^/]*(/.*)$")
    if path then
      return (path:gsub("%%(%x%x)", function(hex) return string.char(tonumber(hex, 16)) end))
    end
  end

  for _, ancestor in ipairs(process and process.ancestors or {}) do
    if ancestor.cwd and ancestor.cwd ~= "" then return ancestor.cwd end
  end
  return nil, err or "Could not read the terminal's working directory"
end

-- ~/.config/me/code-agent picks the agent pane in new Code tabs. It is read on
-- every use because the server never sees exports from a pane's shell.
-- The claude command mirrors the cc alias in shell/rc.d/60-agents.sh.
-- Each command gets the optional first prompt as "$1".
local code_agents = {
  claude = {
    label = "Claude",
    command = 'PATH="$HOME/.local/bin:$PATH"; [ -n "$1" ] || set --; s="$HOME/.claude/brendank.settings.json"; '
      .. 'if [ -r "$s" ]; then exec claude --settings "$s" --model opus --effort high "$@"; fi; exec claude "$@"',
  },
  codex = {
    label = "Codex",
    command = 'PATH="$HOME/.local/bin:$PATH"; [ -n "$1" ] || set --; exec codex --profile brendank "$@"',
  },
}

local function code_agent()
  local file = io.open(os.getenv("HOME") .. "/.config/me/code-agent", "r")
  local name = file and file:read("*a"):match("^%s*(.-)%s*$") or ""
  if file then file:close() end
  if name == "" then name = "claude" end
  local agent = code_agents[name]
  if not agent then error("~/.config/me/code-agent must say claude or codex, not " .. name, 0) end
  return agent
end

local function open_coding_tab(cwd, label, prompt)
  local agent = code_agent()
  local window, open_err = rex.session.new_window{
    window_label = label,
    layout = rex.layout.horizontal(0.6,
      rex.layout.block{
        flavor = "com.superlogical.terminal.shell",
        label = "Neovim",
        options = {
          cwd = cwd,
          shell = "none",
          command = { "sh", "-c", 'PATH="$PATH:/opt/homebrew/bin" exec nvim "+NvimTreeOpen"' },
        },
      },
      rex.layout.block{
        flavor = "com.superlogical.terminal.shell",
        label = agent.label,
        options = {
          cwd = cwd,
          shell = "none",
          command = { "sh", "-c", agent.command, "sh", prompt or "" },
        },
      }
    ),
  }
  if not window then error(open_err, 0) end
  return { window_id = window.window_id, block_ids = window.block_ids }
end

rex.action{
  name = "open_coding_tab",
  title = "Open Neovim and Agent Tab",
  run = function(ctx)
    if not ctx.block_id then error("Open a coding tab from a terminal pane", 0) end
    local cwd, cwd_err = terminal_cwd()
    if not cwd then error(cwd_err, 0) end
    return open_coding_tab(cwd, "Code")
  end,
}
rex.bind("ctrl+e>shift+n", "open_coding_tab")

-- Called by the wt script (bin/wt) after it creates a worktree.
rex.action{
  name = "open_worktree_tab",
  title = "Open Code Tab in Worktree",
  args = { path = "string", label = "string", prompt = "string" },
  run = function(_, args)
    if args.path:sub(1, 1) ~= "/" then error("Expected an absolute worktree path", 0) end
    local label = args.label ~= "" and args.label or args.path:match("[^/]+$")
    return open_coding_tab(args.path, "Code: " .. label, args.prompt)
  end,
}

-- Foreground process names are unreliable for agents: Claude Code runs as a
-- binary named after its version (argv0 is still "claude"). Rex's activity
-- report names the app, which also covers a login wrapper hiding the process.
local agent_apps = { codex = true, ["claude-code"] = true }

local function is_agent_process(foreground)
  local name = foreground and foreground.name or ""
  return name == "codex" or name:match("^codex%-") ~= nil or (foreground and foreground.argv0 == "claude")
end

rex.action{
  name = "draft_code_reference",
  title = "Add File Reference to Agent Draft",
  args = { reference = "string" },
  run = function(ctx, args)
    if not ctx.session_id or not ctx.block_id then error("Open a file in a Rex terminal first", 0) end
    if args.reference == "" or args.reference:find("%c") then
      error("Expected a single-line file reference", 0)
    end
    local view, list_err = rex.call("session.list_blocks", { session_id = ctx.session_id })
    if not view then error(list_err, 0) end

    local window_id
    for _, block in ipairs(view.blocks) do
      if block.block_id == ctx.block_id then
        window_id = block.window_id
        break
      end
    end
    if not window_id then error("Open a file in a Rex tab first", 0) end

    local target, cwd
    local terminal = "com.superlogical.terminal"
    for _, block in ipairs(view.blocks) do
      if block.window_id == window_id and block.block_id ~= ctx.block_id and block.creator_name == terminal then
        local pane = { block_id = block.block_id }
        local process = rex.block.call(terminal, "process", pane)
        local foreground = process and process.foreground
        local name = foreground and foreground.name or ""
        local direct = is_agent_process(foreground)
        local is_agent = direct
        if not is_agent then
          -- Rex can report the login wrapper while the agent owns the terminal.
          local modes = rex.block.call(terminal, "modes", pane)
          if modes and modes.screen == "alternate" and (name == "login" or name == "") then
            local status = rex.block.call(terminal, "program_status", pane)
            for _, record in ipairs(status and status.records or {}) do
              if agent_apps[record.app] then
                is_agent = true
                break
              end
            end
          end
        end
        if is_agent then
          if target then error("More than one agent pane is running in this tab", 0) end
          target, cwd = block.block_id, direct and foreground.cwd
        end
      end
    end
    if not target then error("Start Codex or Claude Code in another pane of this Rex tab", 0) end

    local reference = args.reference
    local prefix = cwd and cwd ~= "" and cwd:gsub("/+$", "") .. "/"
    if prefix and reference:sub(1, #prefix) == prefix then
      reference = reference:sub(#prefix + 1)
    end
    local _, paste_err = rex.call("block.event", {
      session_id = ctx.session_id,
      block_id = target,
      event = { type = "paste", payload = { text = " " .. reference .. " " } },
    })
    if paste_err then error(paste_err, 0) end
    return { reference = reference }
  end,
}

local function git_output(cwd, command)
  local result, err = rex.exec(command, { cwd = cwd })
  if not result then error(err, 0) end
  if not result.ok then error(result.stderr, 0) end
  return result.stdout
end

rex.action{
  name = "pick_git_worktree",
  title = "Open Git Worktree…",
  run = function(ctx)
    if not ctx.block_id then error("Open the worktree picker from a terminal pane", 0) end
    if ctx.server then error("The worktree picker requires a repository on this Rex server", 0) end
    local cwd, cwd_err = terminal_cwd()
    if not cwd then error(cwd_err, 0) end

    local current = git_output(cwd, { "git", "rev-parse", "--show-toplevel" }):gsub("\r?\n$", "")
    local worktrees = git_output(current, { "git", "worktree", "list", "--porcelain", "-z" })
    local items, labels = {}, {}
    for record in worktrees:gmatch("(.-)%z%z") do
      local path = record:match("^worktree ([^%z]+)")
      if path and not record:find("%zbare") and not record:find("%zprunable") then
        local branch = record:match("%zbranch refs/heads/([^%z]+)")
        local head = record:match("%zHEAD (%x+)")
        local title = branch or (head and "Detached at " .. head:sub(1, 7)) or "Detached"
        labels[path] = branch or path:match("[^/]+$") or "Detached"
        items[#items + 1] = {
          id = path,
          title = title,
          subtitle = path,
          detail = path == current and "Current" or nil,
          icon = "branch",
        }
      end
    end

    local path, reason, detail = rex.ui.pick{
      title = "Open Git worktree",
      placeholder = "Filter by branch or path",
      items = items,
    }
    if not path then
      if reason == "cancelled" or reason == "timeout" then return end
      error(detail or "Could not open the worktree picker: " .. tostring(reason), 0)
    end

    local root = git_output(path, { "git", "rev-parse", "--show-toplevel" }):gsub("\r?\n$", "")
    if root ~= path then error("The selected directory is no longer a Git worktree root", 0) end
    return open_coding_tab(root, "Code: " .. labels[path])
  end,
}
rex.bind("ctrl+e>g", "pick_git_worktree")

local function open_git_review(ctx, label, command)
  if not ctx.block_id then error("Open review from a terminal pane", 0) end
  if ctx.server then error("Review requires a worktree on this Rex server", 0) end

  local cwd, cwd_err = terminal_cwd()
  if not cwd then error(cwd_err, 0) end
  local root = git_output(cwd, { "git", "rev-parse", "--show-toplevel" }):gsub("\r?\n$", "")

  local in_app = ctx.origin == "key" or ctx.origin == "palette"
  local window, open_err = rex.session.new_window{
    window_label = label,
    focus = not in_app,
    layout = rex.layout.block{
      flavor = "com.superlogical.terminal.shell",
      options = {
        cwd = root,
        shell = "none",
        command = { "sh", "-c", command },
      },
    },
  }
  if not window then error(open_err, 0) end

  if in_app then
    -- Let Rex.app select the tab after it is added to the session.
    local view, view_err = rex.session.view{}
    if not view then error(view_err, 0) end
    for index, tab in ipairs(view.windows) do
      if tab.window_id == window.window_id then
        rex.client.queue("client.tab.goto", { index = index })
        break
      end
    end
  end
  return { window_id = window.window_id, block_ids = window.block_ids }
end

rex.action{
  name = "review_git_changes",
  title = "Review Git Changes",
  run = function(ctx)
    return open_git_review(ctx, "Review", [[
      # Rex's app environment may not include Homebrew.
      export PATH="$PATH:/opt/homebrew/bin"
      exec nvim -R -n \
        '+nnoremap <C-p> <Cmd>Telescope resume<CR>' \
        '+Telescope git_status'
    ]])
  end,
}
rex.bind("ctrl+e>d", "review_git_changes")

rex.action{
  name = "review_branch_diff",
  title = "Review Branch Diff in Diffview",
  run = function(ctx)
    return open_git_review(ctx, "Diffview", [[
      export PATH="$PATH:/opt/homebrew/bin"
      for base in origin/HEAD origin/main origin/master main master; do
        if git merge-base "$base" HEAD >/dev/null 2>&1; then
          exec nvim -R -n "+DiffviewOpen ${base}...HEAD"
        fi
      done
      exec nvim -R -n '+DiffviewOpen'
    ]])
  end,
}
rex.bind("ctrl+e>shift+d", "review_branch_diff")
