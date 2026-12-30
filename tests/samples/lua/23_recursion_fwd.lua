local fib
fib = function(n) if n < 2 then return n end return fib(n-1) + fib(n-2) end
local fact
local function helper(n, a) if n <= 1 then return a end return helper(n-1, a*n) end
return fib(10) .. "|" .. helper(6, 1)
