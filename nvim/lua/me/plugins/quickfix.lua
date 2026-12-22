return {
  "kevinhwang91/nvim-bqf",
  ft = "qf",
  cond = function() return vim.fn.has("nvim-0.10.4") == 1 end,
  main = "bqf",
  opts = {
    magic_window = false,
    -- Keep the editor text underneath from showing through preview spaces.
    preview = { auto_preview = true, win_height = 16, win_vheight = 16, winblend = 0 },
    -- Keep the editor's tree, review picker, and numbered buffer shortcuts.
    func_map = { nextfile = "", prevfile = "", tabc = "" },
  },
}
