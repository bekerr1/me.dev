local map = vim.keymap.set

-- --- movement -------------------------------------------------------------
-- The main reason to reach for nvim: fast vertical travel through a file.
-- zz recentres so the cursor stays mid-screen instead of walking to the edge.
map("n", "J", "15jzz", { desc = "Down 15 lines" })
map("n", "K", "15kzz", { desc = "Up 15 lines" })
map("v", "J", "15jzz", { desc = "Down 15 lines" })
map("v", "K", "15kzz", { desc = "Up 15 lines" })

map("n", "n", "nzz", { desc = "Next match, centred" })
map("n", "N", "Nzz", { desc = "Previous match, centred" })
map("n", "<C-d>", "<C-d>zz")
map("n", "<C-u>", "<C-u>zz")

-- J is remapped above, so give line-join a home.
map("n", "<leader>j", "J", { desc = "Join lines" })

-- --- registers ------------------------------------------------------------
-- Deletes go to the black hole so a yank survives an intervening delete;
-- use leader-d when the deleted text is actually wanted.
map("n", "d", '"_d')
map("n", "dd", '"_dd')
map("v", "d", '"_d')
map({ "n", "v" }, "<leader>d", "d", { desc = "Delete into the unnamed register" })
map("v", "p", '"0p', { desc = "Paste the last yank, not the last delete" })

-- --- files ----------------------------------------------------------------
map("n", "H", "<cmd>bprevious<cr>", { desc = "Previous open file" })
map("n", "L", "<cmd>bnext<cr>", { desc = "Next open file" })
map("n", "ss", "<cmd>w<cr>", { desc = "Save" })
map("n", "QQ", "<cmd>q<cr>", { desc = "Quit" })
map("n", "<Esc>", "<cmd>nohlsearch<cr>", { desc = "Clear search highlight" })

if vim.fn.has("mac") == 1 then
  map("n", "<leader>p", function()
    local path = vim.api.nvim_buf_get_name(0)
    local filetype = vim.bo.filetype
    if filetype == "NvimTree" then
      local node = require("nvim-tree.api").tree.get_node_under_cursor()
      path = node and node.absolute_path or ""
      filetype = vim.filetype.match({ filename = path })
    end
    if filetype ~= "markdown" or vim.fn.filereadable(path) ~= 1 then
      vim.notify("Select a saved Markdown file to preview", vim.log.levels.WARN)
      return
    end

    local command = { "/usr/bin/open", "-n", "-b", "com.apple.quicklook.qlmanage", "--args", "-p", path }
    vim.system(command, {}, vim.schedule_wrap(function(result)
      if result.code ~= 0 or result.signal ~= 0 then
        vim.notify("Quick Look could not open " .. vim.fn.fnamemodify(path, ":t"), vim.log.levels.ERROR)
      end
    end))
  end, { desc = "Quick Look Markdown file" })
end

-- --- windows --------------------------------------------------------------
map("n", "<C-h>", "<C-w>h")
map("n", "<C-j>", "<C-w>j")
map("n", "<C-k>", "<C-w>k")
map("n", "<C-l>", "<C-w>l")

-- --- diagnostics ----------------------------------------------------------
map("n", "<leader>e", function()
  vim.diagnostic.open_float(nil, { scope = "line" })
end, { desc = "Line diagnostics" })

-- --- terminal -------------------------------------------------------------
map("t", "<Esc><Esc>", [[<C-\><C-n>]], { desc = "Leave terminal mode" })
