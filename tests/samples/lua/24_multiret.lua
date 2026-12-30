local function three() return 1, 2, 3 end
local function pass(...) return ... end
local a, b, c = three()
local t = {three(), three()}        -- first three() truncated to 1, second expands
local x, y = pass(three())
return a..b..c .. "|" .. #t .. "|" .. (x+y) .. "|" .. (table.concat({three()}, "-"))
