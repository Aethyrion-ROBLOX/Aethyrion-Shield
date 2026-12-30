local n = 5
local a = n .. 10 .. 0xF .. 2.5      -- many number..number
local b = 1 ..2 ..3                   -- spaced then glued by minifier
local function f(x) return x .. "!" end
return a .. "|" .. b .. "|" .. f(7) .. "|" .. (10 .. 20)
