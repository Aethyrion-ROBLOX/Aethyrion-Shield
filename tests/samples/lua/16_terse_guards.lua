-- terse one-line guard clauses: `if c then return x end return y`
local function sign(n) if n < 0 then return -1 end if n > 0 then return 1 end return 0 end
local function clamp(x, lo, hi) if x < lo then return lo elseif x > hi then return hi end return x end
local function pick(t, i) if not t then return nil end local v = t[i] if v then return v end return 0 end
return sign(-7) .. "|" .. sign(0) .. "|" .. sign(3) .. "|" .. clamp(99, 0, 10) .. "|" .. pick({4,5,6}, 2)
