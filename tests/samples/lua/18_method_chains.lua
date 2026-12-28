local Builder = {}
Builder.__index = Builder
function Builder.new() return setmetatable({parts = {}}, Builder) end
function Builder:add(x) self.parts[#self.parts+1] = tostring(x); return self end
function Builder:build() return table.concat(self.parts, "-") end
local r = Builder.new():add(1):add("two"):add(3):add(workspace.Name):build()
local s = ("  Hello  "):gsub("%s+", ""):upper()
return r .. "|" .. s
