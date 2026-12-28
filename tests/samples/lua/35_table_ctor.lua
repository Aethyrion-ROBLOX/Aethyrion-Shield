local t = {
  [1] = "a"; [2] = "b",
  name = "test";
  nested = {1, 2, 3,},
  [#"abc"] = "c",
  func = function() return 42 end,
}
return t[1] .. t[2] .. "|" .. t.name .. "|" .. #t.nested .. "|" .. t.func()
