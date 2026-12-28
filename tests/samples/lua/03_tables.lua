local inv = {}
inv["Sword"] = {count = 3, dmg = 25}
inv["Shield"] = {count = 1, dmg = 0}
inv.Potion = {count = 10, dmg = -5}
local names = {}
for k in pairs(inv) do names[#names+1] = k end
table.sort(names)
local total = 0
for _, name in ipairs(names) do total = total + inv[name].count end
local nested = {a = {b = {c = {d = 42}}}}
return table.concat(names, ",") .. "|" .. total .. "|" .. nested.a.b.c.d
