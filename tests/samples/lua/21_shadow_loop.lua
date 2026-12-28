local i = 99
local acc = {}
for i = 1, 3 do          -- loop i shadows outer i
  local i = i * 10       -- inner i shadows loop i
  acc[#acc+1] = i
end
return table.concat(acc, ",") .. "|" .. i   -- outer i still 99
