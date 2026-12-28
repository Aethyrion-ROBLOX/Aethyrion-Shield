-- function values as operands / IIFE / functions in tables (render stress)
local x = (function() return 10 end)()
local pickFn = true and function() return "A" end or function() return "B" end
local handlers = { onHit = function(d) return d * 2 end, onHeal = function(h) return h + 1 end }
local y = (function(a, b) local s = a if b then s = s + b end return s end)(5, 3)
return x .. "|" .. pickFn() .. "|" .. handlers.onHit(7) .. "|" .. handlers.onHeal(4) .. "|" .. y
