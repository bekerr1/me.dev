-- Open buffers across the top, editing status along the bottom.
local keys = {}
for index = 1, 9 do
  keys[index] = { "<C-t>" .. index, "<cmd>LualineBuffersJump! " .. index .. "<cr>", desc = "Go to open file " .. index }
end

return {
  "nvim-lualine/lualine.nvim",
  event = "VeryLazy",
  keys = keys,
  dependencies = { "nvim-tree/nvim-web-devicons" },
  opts = {
    options = {
      theme = "kanagawa",
      icons_enabled = true,
      -- Plain separators: no powerline glyphs, so the bar renders correctly
      -- over ssh on a machine without a patched font.
      component_separators = { left = "│", right = "│" },
      section_separators = { left = "", right = "" },
      globalstatus = true,
      disabled_filetypes = { statusline = { "NvimTree" } },
    },
    tabline = {
      lualine_a = {
        { "buffers", mode = 2, max_length = function() return vim.o.columns end },
      },
    },
    sections = {
      lualine_a = { { "mode", fmt = function(s) return s:sub(1, 1) end } },
      lualine_b = {
        {
          "branch",
          fmt = function(s)
            -- Long feature-branch names would otherwise push the filename off.
            return #s > 20 and s:sub(1, 17) .. "…" or s
          end,
        },
        "diff",
      },
      lualine_c = {
        { "filename", path = 1, symbols = { modified = " ●", readonly = " ", newfile = " " } },
      },
      lualine_x = {
        { "diagnostics", sources = { "nvim_diagnostic" } },
        "filetype",
      },
      lualine_y = { "progress" },
      lualine_z = { "location" },
    },
    inactive_sections = {
      lualine_c = { { "filename", path = 1 } },
      lualine_x = { "location" },
    },
    extensions = { "nvim-tree", "lazy", "quickfix", "man" },
  },
}
