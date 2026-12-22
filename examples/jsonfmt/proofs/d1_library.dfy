module RepoDiscoFeature {
  type Positive = d: int | d > 0 witness 1

  datatype Json = Null | Boolean(flag: bool) | Number(num: int, den: Positive)
                | Text(chars: string) | Array(items: seq<Json>)
                | Object(fields: map<string, Json>)

  ghost predicate Same(left: Json, right: Json)
    decreases left
  {
    match left
    case Null => right.Null?
    case Boolean(b) => right.Boolean? && b == right.flag
    case Number(n, d) => right.Number? && n * right.den == right.num * d
    case Text(s) => right.Text? && s == right.chars
    case Array(a) =>
      (right.Array? && |a| == |right.items| &&
       (forall i: int :: 0 <= i < |a| ==> Same(a[i], right.items[i])))
    case Object(m) =>
      (right.Object? && m.Keys == right.fields.Keys &&
       (forall k: string :: k in m ==> Same(m[k], right.fields[k])))
  }

  method JsonEqual(left: Json, right: Json) returns (equal: bool)
    ensures equal <==> Same(left, right)
    decreases left
  {
    match left {
      case Null => return right.Null?;
      case Boolean(b) => return right.Boolean? && b == right.flag;
      case Number(n, d) => return right.Number? && n * right.den == right.num * d;
      case Text(s) => return right.Text? && s == right.chars;
      case Array(a) =>
        if !right.Array? || |a| != |right.items| { return false; }
        var i := 0;
        while i < |a|
          invariant 0 <= i <= |a|
          invariant forall j: int :: 0 <= j < i ==> Same(a[j], right.items[j])
          decreases |a| - i
        {
          var matches := JsonEqual(a[i], right.items[i]);
          if !matches {
            assert !Same(a[i], right.items[i]);
            return false;
          }
          i := i + 1;
        }
        return true;
      case Object(m) =>
        if !right.Object? || m.Keys != right.fields.Keys { return false; }
        var pending := m.Keys;
        while pending != {}
          invariant pending <= m.Keys
          invariant forall k: string :: k in m && k !in pending ==> Same(m[k], right.fields[k])
          decreases pending
        {
          var k :| k in pending;
          var matches := JsonEqual(m[k], right.fields[k]);
          if !matches {
            assert !Same(m[k], right.fields[k]);
            return false;
          }
          pending := pending - {k};
        }
        return true;
    }
  }
}