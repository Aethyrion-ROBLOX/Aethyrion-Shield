local vals = {0, -0, 007, 0xFF, 0xabc, 3.14, 1e3, 2.5e-2, .5, 100000000000}
local parts = {}
for _, v in ipairs(vals) do parts[#parts+1] = tostring(v) end
local hexfloat = 255 // 2            -- floor div
return table.concat(parts, ",") .. "|" .. hexfloat
