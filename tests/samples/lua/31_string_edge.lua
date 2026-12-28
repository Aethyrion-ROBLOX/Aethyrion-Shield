local s1 = "tab\tnewline\nquote\"end"
local s2 = 'single\'quote'
local s3 = "bytes\65\66\67"       -- ABC
local s4 = "\x48\x49"               -- HI
local concat = #s1 .. "|" .. s2 .. "|" .. s3 .. "|" .. s4
return concat
