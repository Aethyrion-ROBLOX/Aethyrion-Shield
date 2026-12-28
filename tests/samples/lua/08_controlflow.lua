local out = {}
for i = 1, 20 do
  if i % 15 == 0 then out[#out+1] = "FB"
  elseif i % 3 == 0 then out[#out+1] = "F"
  elseif i % 5 == 0 then out[#out+1] = "B"
  else out[#out+1] = tostring(i) end
end
local i, acc = 1, 0
while i <= 10 do acc = acc + i; i = i + 1 end
local j = 0
repeat j = j + 1 until j >= 5
-- break
local found = -1
for k = 1, 100 do if k * k > 50 then found = k; break end end
return table.concat(out, ",") .. "|" .. acc .. "|" .. j .. "|" .. found
