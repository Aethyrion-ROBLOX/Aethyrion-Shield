local z = 0
local lead = 007          -- leading zeros
local big = 999999999999  -- 12 digits
local neg = -42
local mix = {1, 2, 3, 10, 100}
local s = 0
for _, v in ipairs(mix) do s = s + v end
local idx = mix[3] + mix[#mix]
return string.format("%d|%d|%d|%d|%d|%d", z, lead, big, neg, s, idx)
