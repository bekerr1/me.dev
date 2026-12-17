if vim.fn.has("nvim-0.11") == 0 then return end

-- Rex can start Neovim without the interactive shell's PATH.
local bin = vim.fn.expand("~/.local/bin")
local path = vim.env.PATH or ""
if not (":" .. path .. ":"):find(":" .. bin .. ":", 1, true) then
  vim.env.PATH = path .. ":" .. bin
end

vim.api.nvim_create_autocmd("LspAttach", {
  group = vim.api.nvim_create_augroup("me-lsp", { clear = true }),
  callback = function(event)
    vim.keymap.set("n", "gd", vim.lsp.buf.definition, { buffer = event.buf, desc = "Go to definition" })
    vim.keymap.set("n", "<leader>k", vim.lsp.buf.hover, { buffer = event.buf, desc = "Symbol documentation" })
  end,
})

if vim.fn.executable("gopls") == 1 then
  vim.lsp.enable("gopls")
end
