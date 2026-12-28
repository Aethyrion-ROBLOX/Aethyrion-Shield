local name = "Roblox"
local level = 42
local nested = "pre"
local msg = `Hello {name}, level {level}!`
local calc = `sum={1 + 2 + 3} done`
local chain = `{nested}-{string.upper(name)}-{level * 2}`
return msg .. "|" .. calc .. "|" .. chain
