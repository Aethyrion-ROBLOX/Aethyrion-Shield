-- numbers adjacent to concatenation in many shapes (token-gluing stress)
local n = 5
local parts = n .. "," .. 10 .. "," .. 0xA .. "," .. 2.5
local a = 100
local b = a..a..a
local function f(x) return x..":"..(x*2) end
return parts .. "|" .. b .. "|" .. f(3)
