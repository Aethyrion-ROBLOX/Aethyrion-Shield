--!strict
type State = {count: number, name: string}
local function makeState(name: string): State
  return {count = 0, name = name}
end
local s: State = makeState("player")
for i: number = 1, 5 do
  s.count = s.count + (if i % 2 == 0 then 10 else 1)
end
local summary = `{s.name}: {s.count}`
local casted = (s.count :: any)
return summary .. "|" .. casted
