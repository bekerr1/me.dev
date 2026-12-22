-- Fuzzy finding. Ripgrep does the searching, so live_grep is fast even in
-- large repos; without rg on PATH, grep falls back to being unusably slow.
return {
  "nvim-telescope/telescope.nvim",
  dependencies = {
    "nvim-lua/plenary.nvim",
    {
      -- Native sorter. Skipped automatically on machines without a compiler.
      "nvim-telescope/telescope-fzf-native.nvim",
      build = "make",
      cond = function() return vim.fn.executable("make") == 1 end,
    },
  },
  cmd = "Telescope",
  keys = {
    { "<leader>gs", "<cmd>Telescope git_status<cr>", desc = "Git status" },
    { "<leader>gc", "<cmd>Telescope git_commits<cr>", desc = "Repository commits" },
    { "<leader>gl", function()
      local file = vim.api.nvim_buf_get_name(0)
      if vim.bo.buftype ~= "" or file == "" then
        vim.notify("Open a file to view its Git log", vim.log.levels.WARN)
        return
      end
      require("telescope.builtin").git_bcommits({ cwd = vim.fs.dirname(file) })
    end, desc = "Git log for this file" },
    { "<leader>ff", "<cmd>Telescope find_files<cr>", desc = "Find files" },
    { "<leader>fg", "<cmd>Telescope live_grep<cr>", desc = "Grep project" },
    { "<leader>fb", "<cmd>Telescope buffers<cr>", desc = "Buffers" },
    { "<leader>fh", "<cmd>Telescope help_tags<cr>", desc = "Help tags" },
    { "<leader>fr", "<cmd>Telescope oldfiles<cr>", desc = "Recent files" },
    { "<leader>fc", "<cmd>Telescope current_buffer_fuzzy_find<cr>", desc = "Search this buffer" },
    { "<leader>fw", "<cmd>Telescope grep_string<cr>", desc = "Grep word under cursor" },
    { "<leader>fd", "<cmd>Telescope diagnostics<cr>", desc = "Diagnostics" },
  },
  opts = function()
    local actions = require("telescope.actions")
    local action_state = require("telescope.actions.state")

    local function show_commit(prompt)
      local commit = action_state.get_selected_entry()
      if not commit then return end
      local cwd = action_state.get_current_picker(prompt).cwd
      local patch = vim.system({
        "git", "--no-pager", "show", "--no-color", "--no-ext-diff", "--no-textconv",
        "--stat", "--patch", "--diff-merges=first-parent", commit.value, "--",
      }, { cwd = cwd, text = true }):wait()
      if patch.code ~= 0 then
        vim.notify(vim.trim(patch.stderr), vim.log.levels.ERROR)
        return
      end

      actions.close(prompt)
      vim.cmd.tabnew()
      local buf = vim.api.nvim_get_current_buf()
      vim.bo.buftype = "nofile"
      vim.bo.bufhidden = "wipe"
      vim.bo.buflisted = false
      vim.api.nvim_buf_set_lines(buf, 0, -1, false, vim.split(patch.stdout, "\n", { plain = true }))
      vim.bo.filetype = "diff"
      vim.bo.modifiable = false
      vim.keymap.set("n", "q", "<cmd>close<cr>", { buffer = buf, desc = "Close commit diff" })
    end

    return {
      defaults = {
        prompt_prefix = "  ",
        selection_caret = "▌ ",
        path_display = { "truncate" },
        sorting_strategy = "ascending",
        layout_config = { horizontal = { prompt_position = "top", preview_width = 0.55 } },
        vimgrep_arguments = {
          "rg", "--color=never", "--no-heading", "--with-filename",
          "--line-number", "--column", "--smart-case", "--hidden",
          "--glob", "!**/.git/*",
          "--glob", "!**/node_modules/*",
        },
        mappings = {
          i = {
            ["<Esc>"] = actions.close,      -- one keypress out, no normal mode detour
            ["<C-j>"] = actions.move_selection_next,
            ["<C-k>"] = actions.move_selection_previous,
            ["<C-u>"] = false,              -- free it up to clear the prompt
          },
        },
      },
      pickers = {
        find_files = { hidden = true, find_command = { "rg", "--files", "--hidden", "--glob", "!**/.git/*" } },
        buffers = { sort_mru = true, ignore_current_buffer = true },
        git_commits = {
          attach_mappings = function(_, map)
            actions.select_default:replace(show_commit)
            for _, mode in ipairs({ "m", "s", "h" }) do
              map({ "i", "n" }, "<C-r>" .. mode, { "<Nop>", type = "command" })
            end
            return true
          end,
        },
        git_bcommits = {
          prompt_title = "Git File Log",
          attach_mappings = function()
            actions.select_default:replace(show_commit)
            return true
          end,
        },
      },
    }
  end,
  config = function(_, opts)
    local telescope = require("telescope")
    telescope.setup(opts)
    pcall(telescope.load_extension, "fzf")
  end,
}
