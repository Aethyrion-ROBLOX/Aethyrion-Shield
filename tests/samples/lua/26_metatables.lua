local Base = {}; Base.__index = Base
function Base.new(v) return setmetatable({v=v}, Base) end
function Base:get() return self.v end
local Derived = setmetatable({}, {__index = Base})
Derived.__index = Derived
function Derived.new(v) local o = Base.new(v); return setmetatable(o, Derived) end
function Derived:double() return self.v * 2 end
local mt = { __call = function(self, x) return x + self.base end,
             __add  = function(a, b) return a.v + b.v end }
local callable = setmetatable({base = 100}, mt)
local d = Derived.new(5)
local a = setmetatable({v=3}, mt); local b = setmetatable({v=4}, mt)
return d:get() .. "|" .. d:double() .. "|" .. callable(7) .. "|" .. (a + b)
