-- operator precedence, integer/float, modulo, power, negatives, big & hex
local a = 2 + 3 * 4 - 10 / 2        -- 9.0
local b = 2 ^ 10 % 1000             -- 24.0
local c = -5 + -3 - -2              -- -6
local d = 0xFF + 0x10              -- 271
local e = 1000000 * 1000           -- 1e9
local f = (7 // 2)                  -- floor div (Lua 5.3+)
local g = 3.5 .. "x" .. 5 .. "y"    -- number..concat edge
return string.format("%.1f|%.1f|%d|%d|%d|%d|%s", a, b, c, d, e, f, g)
