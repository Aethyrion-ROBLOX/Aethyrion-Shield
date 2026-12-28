--!strict
type Vector2 = {x: number, y: number}
type Dict<K, V> = {[K]: V}
local function add(a: number, b: number): number
  return a + b
end
local point: Vector2 = {x = 3, y = 4}
local scores: Dict<string, number> = {alice = 10, bob = 20}
local total: number = add(point.x, point.y)
local raw = ("50" :: any) :: string
export type Public = {id: number}
local p: Public = {id = 99}
return total .. "|" .. scores.alice .. "|" .. scores.bob .. "|" .. p.id
