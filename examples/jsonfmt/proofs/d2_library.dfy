module RepoDiscoFeature {
  type Positive = n: int | n > 0 witness 1

  datatype Json = Null | Boolean(bit: bool) | Number(num: int, den: Positive) | Text(points: seq<int>) | Array(items: Items) | Object(fields: Fields)
  datatype Items = EndItems | Item(element: Json, remaining: Items)
  datatype Fields = EndFields | Field(key: seq<int>, value: Json, remaining: Fields)
  datatype LookupResult = Missing | Found(value: Json)

  function Lookup(fields: Fields, key: seq<int>): LookupResult
    ensures Lookup(fields, key) == (if fields.EndFields? then Missing else if fields.key == key then Found(fields.value) else Lookup(fields.remaining, key))
    decreases fields
  {
    match fields
    case EndFields => Missing
    case Field(k, v, rest) => if k == key then Found(v) else Lookup(rest, key)
  }

  function FieldCount(fields: Fields): nat
    ensures FieldCount(fields) == (if fields.EndFields? then 0 else 1 + FieldCount(fields.remaining))
    decreases fields
  {
    match fields
    case EndFields => 0
    case Field(_, _, rest) => 1 + FieldCount(rest)
  }

  ghost predicate Same(left: Json, right: Json)
    decreases left
  {
    match left
    case Null => right.Null?
    case Boolean(b) => right.Boolean? && b == right.bit
    case Number(n, d) => right.Number? && n * right.den == right.num * d
    case Text(s) => right.Text? && s == right.points
    case Array(xs) => right.Array? && SameItems(xs, right.items)
    case Object(fs) => right.Object? && FieldCount(fs) == FieldCount(right.fields) && SameFields(fs, right.fields)
  }

  ghost predicate SameItems(xs: Items, ys: Items)
    decreases xs
  {
    match xs
    case EndItems => ys.EndItems?
    case Item(x, rest) => ys.Item? && Same(x, ys.element) && SameItems(rest, ys.remaining)
  }

  ghost predicate SameFields(fs: Fields, target: Fields)
    decreases fs
  {
    match fs
    case EndFields => true
    case Field(k, v, rest) =>
      var hit := Lookup(target, k);
      hit.Found? && Same(v, hit.value) && SameFields(rest, target)
  }

  function JsonEqual(left: Json, right: Json): bool
    ensures JsonEqual(left, right) == Same(left, right)
    decreases left
  {
    match left
    case Null => right.Null?
    case Boolean(b) => right.Boolean? && b == right.bit
    case Number(n, d) => right.Number? && n * right.den == right.num * d
    case Text(s) => right.Text? && s == right.points
    case Array(xs) => right.Array? && ItemsEqual(xs, right.items)
    case Object(fs) => right.Object? && FieldCount(fs) == FieldCount(right.fields) && FieldsMatch(fs, right.fields)
  }

  function ItemsEqual(xs: Items, ys: Items): bool
    ensures ItemsEqual(xs, ys) == SameItems(xs, ys)
    decreases xs
  {
    match xs
    case EndItems => ys.EndItems?
    case Item(x, rest) => ys.Item? && JsonEqual(x, ys.element) && ItemsEqual(rest, ys.remaining)
  }

  function FieldsMatch(fs: Fields, target: Fields): bool
    ensures FieldsMatch(fs, target) == SameFields(fs, target)
    decreases fs
  {
    match fs
    case EndFields => true
    case Field(k, v, rest) =>
      var hit := Lookup(target, k);
      hit.Found? && JsonEqual(v, hit.value) && FieldsMatch(rest, target)
  }
}