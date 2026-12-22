# RepoDisco

RepoDisco tests whether AI-generated changes to a library improve the applications that use it. A coding agent chooses a change and writes a specification. Once [Dafny](https://github.com/dafny-lang/dafny) verifies the new function against that specification, RepoDisco runs the same application with and without the patch.

## When `[true]` equals `[1]`

`jsonfmt` uses JMESPath to query JSON. When comparing arrays, JMESPath 1.1.0 fell back to Python’s equality rules, where `True == 1`. The app’s own tests missed the bug. A JMESPath contributor’s regression tests exposed it.

| Check in `jsonfmt` | Released library | Each fix |
| --- | ---: | ---: |
| Does `[true]` equal `[1]`? | `true` | `false` |
| Original command-line tests passed | 28/28 | 28/28 |
| Targeted queries answered correctly | 8/29 | **29/29** |

Each of the agent’s three fixes used a [verified comparison function](examples/jsonfmt/proofs/d1_library.dfy). Restoring just the original comparison result brought back all 21 errors.

Run the comparison offline with Python 3.11+ from the repository root.

```sh
python3 -I -S -B examples/jsonfmt/replay.py
```

[Experiment details](examples/jsonfmt/README.md) · [Two-file repair](examples/repair/README.md) · [Repair agent](repodisco/agent.py) · [Tests](tests/README.md)

RepoDisco extends [Formal Disco](https://github.com/metareflection/formal-disco) with multi-file repair and experiments across projects.
