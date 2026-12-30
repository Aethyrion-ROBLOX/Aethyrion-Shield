-- classic Roblox metatable OOP
local Account = {}
Account.__index = Account
function Account.new(balance)
  return setmetatable({balance = balance or 0}, Account)
end
function Account:Deposit(n) self.balance = self.balance + n; return self end
function Account:Withdraw(n)
  if n > self.balance then return false end
  self.balance = self.balance - n
  return true
end
function Account:Get() return self.balance end
local acc = Account.new(100)
acc:Deposit(50):Deposit(25)
local ok = acc:Withdraw(60)
return string.format("%d|%s", acc:Get(), tostring(ok))
