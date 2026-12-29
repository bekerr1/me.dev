if vim.fn.has("nvim-0.11") == 0 then return end

-- Rex can start Neovim without the interactive shell's PATH.
local bin = vim.fn.expand("~/.local/bin")
local path = vim.env.PATH or ""
if not (":" .. path .. ":"):find(":" .. bin .. ":", 1, true) then
  vim.env.PATH = path .. ":" .. bin
end

-- Ctrl-o and Ctrl-i walk the tag stack instead of the jump list. Neovim adds to
-- it for code jumps only, so searches, G, and similar motions are skipped.
local left_from = {} -- [window][tag stack index]: where Ctrl-o was pressed

local function code_jump_back()
  local win = vim.api.nvim_get_current_win()
  for _ = 1, vim.v.count1 do
    local index = vim.fn.gettagstack(win).curidx - 1
    if index < 1 then
      vim.notify("No earlier code jump")
      return
    end
    local pos = vim.fn.getpos(".")
    pos[1] = vim.api.nvim_get_current_buf()
    local ok, err = pcall(vim.cmd, "silent pop")
    if not ok then
      vim.notify(err, vim.log.levels.WARN)
      return
    end
    left_from[win] = left_from[win] or {}
    left_from[win][index] = pos
  end
end

-- :tag would look the name up again, so return to the recorded position.
local function code_jump_forward()
  local win = vim.api.nvim_get_current_win()
  for _ = 1, vim.v.count1 do
    local stack = vim.fn.gettagstack(win)
    local pos = stack.curidx <= stack.length and (left_from[win] or {})[stack.curidx]
    if not pos or not vim.api.nvim_buf_is_valid(pos[1]) then
      vim.notify("No later code jump")
      return
    end
    vim.api.nvim_win_set_buf(win, pos[1])
    vim.fn.cursor(pos[2], pos[3])
    vim.cmd("normal! zv")
    vim.fn.settagstack(win, { curidx = stack.curidx + 1 })
  end
end

vim.keymap.set("n", "<C-o>", code_jump_back, { desc = "Back through code jumps" })
vim.keymap.set("n", "<C-i>", code_jump_forward, { desc = "Forward through code jumps" })

-- These open a list, and choosing from it does not touch the tag stack. Record
-- the starting point when the list opens.
local function list_from_here(request)
  return function()
    local win = vim.api.nvim_get_current_win()
    local from = vim.fn.getpos(".")
    from[1] = vim.api.nvim_get_current_buf()
    local item = { tagname = vim.fn.expand("<cword>"), from = from }
    request({
      on_list = function(list)
        vim.fn.settagstack(win, { items = { item } }, "t")
        vim.fn.setqflist({}, " ", list)
        vim.cmd("botright copen")
      end,
    })
  end
end

vim.api.nvim_create_autocmd("LspAttach", {
  group = vim.api.nvim_create_augroup("me-lsp", { clear = true }),
  callback = function(event)
    local function map(key, action, desc)
      vim.keymap.set("n", key, action, { buffer = event.buf, desc = desc })
    end
    map("gd", vim.lsp.buf.definition, "Go to definition")
    map("gri", list_from_here(vim.lsp.buf.implementation), "Go to implementation")
    map("grr", list_from_here(function(opts) vim.lsp.buf.references(nil, opts) end), "Find references")
    map("<leader>k", vim.lsp.buf.hover, "Symbol documentation")
  end,
})

if vim.fn.executable("gopls") == 1 then
  vim.lsp.enable("gopls")
end
