local function deep(n)
  local total = 0
  for i = 1, n do
    for j = 1, n do
      if (i + j) % 2 == 0 then
        local k = 0
        while k < j do
          do local tmp = i * j end
          total = total + 1
          k = k + 1
        end
      end
    end
  end
  return total
end
return deep(5)
