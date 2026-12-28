local function classify(n: number): string
  local kind = if n < 0 then "neg" elseif n == 0 then "zero" else "pos"
  return kind
end
local x = 5
local label = if x > 3 then (if x > 10 then "big" else "mid") else "small"
return classify(-2) .. "|" .. classify(0) .. "|" .. classify(7) .. "|" .. label
