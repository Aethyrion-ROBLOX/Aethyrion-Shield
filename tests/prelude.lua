-- Deterministic Roblox-ish stub environment so "game file"-shaped scripts
-- (method calls, Instance trees, Vector3, events, task.wait, ...) run under
-- a plain Lua VM. Nothing here is random or time-dependent, so a script's
-- return value is a stable signature we can compare before/after obfuscation.
print = function() end        -- silence; tests return values, never print
warn  = function() end

-- Vector3-ish value type with operators + a method.
local V = {}
V.__index = V
function V.new(x, y, z) return setmetatable({X=x or 0, Y=y or 0, Z=z or 0}, V) end
function V.__add(a, b) return V.new(a.X+b.X, a.Y+b.Y, a.Z+b.Z) end
function V.__eq(a, b) return a.X==b.X and a.Y==b.Y and a.Z==b.Z end
function V:Magnitude() return (self.X*self.X + self.Y*self.Y + self.Z*self.Z) end
function V:ToString() return "("..self.X..","..self.Y..","..self.Z..")" end
Vector3 = V

-- Minimal Instance tree with FindFirstChild / children / a fired event.
local Signal = {}
Signal.__index = Signal
function Signal.new() return setmetatable({_h={}}, Signal) end
function Signal:Connect(fn) self._h[#self._h+1] = fn; return {Disconnect=function() end} end
function Signal:Fire(...) for _,fn in ipairs(self._h) do fn(...) end end

local Inst = {}
Inst.__index = Inst
function Inst.new(cls, name)
  local self = setmetatable({ClassName=cls, Name=name, _children={}, Value=0}, Inst)
  self.Changed = Signal.new()
  return self
end
function Inst:Add(child) self._children[#self._children+1] = child; return child end
function Inst:FindFirstChild(n)
  for _,c in ipairs(self._children) do if c.Name == n then return c end end
  return nil
end
function Inst:GetChildren() return self._children end

Instance = { new = function(cls) return Inst.new(cls, cls) end }

game = Inst.new("DataModel", "game")
workspace = game:Add(Inst.new("Workspace", "Workspace"))

task = { wait = function() return 0 end, spawn = function(f, ...) f(...) end,
         defer = function(f, ...) f(...) end }
wait = function() return 0 end
tick = function() return 0 end
os = os or {}; os.time = function() return 0 end
