-- ModuleScript pattern: return a table of functions whose KEYS must stay stable
local M = {}
local secret = 7
function M.Add(a, b) return a + b + secret end
function M.Mul(a, b) return a * b end
M.Version = "1.2.3"
local function helper(x) return x * x end   -- file-local, safe to rename
function M.Square(x) return helper(x) end
return M.Add(3, 4) .. "|" .. M.Mul(6, 7) .. "|" .. M.Version .. "|" .. M.Square(5)
