local function find_python()
  for _, executable in ipairs({ "python3", "python3.13", "/opt/homebrew/bin/python3.13", "/usr/local/bin/python3.13" }) do
    local path = vim.fn.exepath(executable)
    if path ~= "" then
      vim.fn.system({ path, "-c", "import sys; sys.exit(sys.version_info < (3, 10))" })
      if vim.v.shell_error == 0 then return path end
    end
  end
end

return {
  "tomskopek/lsp-openapi",
  ft = "yaml",
  cond = function()
    return vim.fn.has("nvim-0.11") == 1
  end,
  config = function(plugin)
    local python = find_python()
    if not python then
      vim.notify("OpenAPI navigation requires Python 3.10 or newer", vim.log.levels.WARN)
      return
    end
    vim.lsp.config("lsp_openapi", { cmd = { python, plugin.dir .. "/server.py" } })
    vim.lsp.enable("lsp_openapi")
  end,
}
