local function fact(n) if n <= 1 then return 1 end return n * fact(n-1) end
local function fib(n)
  if n < 2 then return n end
  return fib(n-1) + fib(n-2)
end
-- mutual recursion
local isEven, isOdd
isEven = function(n) if n == 0 then return true end return isOdd(n-1) end
isOdd  = function(n) if n == 0 then return false end return isEven(n-1) end
return string.format("%d|%d|%s|%s", fact(6), fib(12), tostring(isEven(10)), tostring(isOdd(7)))
