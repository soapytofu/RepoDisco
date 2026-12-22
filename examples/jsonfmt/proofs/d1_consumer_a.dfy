module RepoDiscoFeature {
  type Positive = d: int | d > 0 witness 1

  datatype Json = Null
                | Boolean(flag: bool)
                | Number(numerator: int, denominator: Positive)
                | Text(points: seq<int>)
                | Array(elements: seq<Json>)
                | Object(fields: map<seq<int>, Json>)

  ghost predicate SameValue(left: Json, right: Json)
    decreases left
  {
    match left
    case Null => right.Null?
    case Boolean(b) => right.Boolean? && b == right.flag
    case Number(n, d) => right.Number? && n * right.denominator == right.numerator * d
    case Text(s) => right.Text? && s == right.points
    case Array(a) => (
      right.Array? && |a| == |right.elements| &&
      (forall i: int :: 0 <= i < |a| ==> SameValue(a[i], right.elements[i]))
    )
    case Object(m) => (
      right.Object? && m.Keys == right.fields.Keys &&
      (forall k :: k in m ==> SameValue(m[k], right.fields[k]))
    )
  }

  function JsonEqual(left: Json, right: Json): bool
    ensures JsonEqual(left, right) == SameValue(left, right)
    decreases left
  {
    match left
    case Null => right.Null?
    case Boolean(b) => right.Boolean? && b == right.flag
    case Number(n, d) => right.Number? && n * right.denominator == right.numerator * d
    case Text(s) => right.Text? && s == right.points
    case Array(a) => (
      right.Array? && |a| == |right.elements| &&
      (forall i: int :: 0 <= i < |a| ==> JsonEqual(a[i], right.elements[i]))
    )
    case Object(m) => (
      right.Object? && m.Keys == right.fields.Keys &&
      (forall k :: k in m ==> JsonEqual(m[k], right.fields[k]))
    )
  }
}