-- uses the stubbed Instance/Signal/Vector3 API, event handlers, method calls
local part = workspace:Add(Instance.new("Part"))
part.Name = "Platform"
local hits = 0
part.Changed:Connect(function(v) hits = hits + v end)
part.Changed:Connect(function(v) hits = hits + v * 10 end)
for i = 1, 3 do part.Changed:Fire(i) end
local found = workspace:FindFirstChild("Platform")
local pos = Vector3.new(3, 4, 0)
local pos2 = pos + Vector3.new(1, 1, 1)
return string.format("%d|%s|%s|%d", hits, tostring(found ~= nil), pos2:ToString(), pos:Magnitude())
