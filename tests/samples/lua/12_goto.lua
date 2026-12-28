-- goto/label present -> flatten & junk must skip these blocks safely
local acc = 0
for i = 1, 10 do
  if i % 2 == 0 then goto continue end
  acc = acc + i
  ::continue::
end
return acc
