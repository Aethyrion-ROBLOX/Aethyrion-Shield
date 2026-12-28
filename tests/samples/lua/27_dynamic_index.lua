local t = {}
for i = 1, 5 do t["k"..i] = i * i end
local keys = {"k1","k3","k5"}
local s = 0
for _, k in ipairs(keys) do s = s + t[k] end
local nested = {a={b={c=42}}}
local path = {"a","b","c"}
local cur = nested
for _, p in ipairs(path) do cur = cur[p] end
return s .. "|" .. cur
