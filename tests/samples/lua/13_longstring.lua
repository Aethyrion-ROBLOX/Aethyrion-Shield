local template = [[
Line one
Line two with "quotes" and 'apostrophes'
Tabs:	and symbols: {} [] () <> == ~= ..
]]
local count = 0
for _ in string.gmatch(template, "Line") do count = count + 1 end
return count .. "|" .. #template
