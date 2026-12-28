local s = "Hello, Roblox World!"
local parts = {}
for word in string.gmatch(s, "%a+") do parts[#parts+1] = word end
local joined = table.concat(parts, "-")
local rev = string.reverse(joined)
local up = string.upper(string.sub(joined, 1, 5))
local n = select("#", string.byte(s, 1, -1))
local fmt = string.format("[%s][%s][%d]", up, rev, n)
return fmt .. "|" .. tostring(#s)
