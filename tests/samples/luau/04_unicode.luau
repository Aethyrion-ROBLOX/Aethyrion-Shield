local cafe = "caf\u{e9}"
local emoji = "star\u{2b50}end"
local mixed = `greet: \u{48}\u{69}`
return cafe .. "|" .. #emoji .. "|" .. mixed
