local function find(t, target)
  for i, row in ipairs(t) do
    for j, v in ipairs(row) do
      if v == target then return i, j end
    end
  end
  return -1, -1
end
local grid = {{1,2,3},{4,5,6},{7,8,9}}
local i, j = find(grid, 8)
return i .. "," .. j
