--!strict
-- Luau-only runtime operators left intact in output: += family + continue
local function tally(items: {number}): number
  local sum: number = 0
  for _, v in ipairs(items) do
    if v < 0 then continue end
    sum += v
    sum *= 1
  end
  return sum
end
return tally({3, -1, 4, -2, 5})
