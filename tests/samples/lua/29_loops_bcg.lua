local out = {}
for i = 1, 10 do
  if i % 2 == 0 then goto cont end
  if i > 7 then break end
  out[#out+1] = i
  ::cont::
end
local j, total = 0, 0
while true do j = j + 1; if j > 5 then break end; total = total + j end
local k = 0
repeat k = k + 1 until k >= 3
return table.concat(out, ",") .. "|" .. total .. "|" .. k
