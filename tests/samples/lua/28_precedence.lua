local a = 2 ^ 2 ^ 3            -- right assoc -> 2^(2^3)=256
local b = -2 ^ 2              -- -(2^2) = -4
local c = 1 + 2 * 3 - 4 / 2   -- 5
local d = (1 == 1) and 2 or 3 -- 2
local e = not (1 > 2)         -- true
local f = 10 % 3 + 2 * 2      -- 1 + 4 = 5
local g = "a" .. "b" .. "c"   -- right assoc concat
return string.format("%d|%d|%d|%d|%s|%d|%s", a, b, c, d, tostring(e), f, g)
