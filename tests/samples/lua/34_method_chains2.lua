local s = ("  Hello World  "):gsub("%s+$",""):gsub("^%s+",""):upper()
local t = {}
function t.add(self, x) self.last = x; return self end
t.last = 0
t:add(1):add(2):add(3)
return s .. "|" .. t.last
