# RepoDisco

RepoDisco tests whether a formally verified library patch fixes a bug users see in a real application.

[Formal Disco](https://github.com/metareflection/formal-disco#overview) uses language models and verifier feedback to generate, repair, and extend programs. Its [repair worker](https://github.com/metareflection/formal-disco/blob/3d9a57fdc3f8d59a2547345dd16a3654fe3eb5a1/worker/llm_fixer.py#L59-L118) edits one file at a time.

## What I added

- **[Multi-file repair](repodisco/agent.py)** — I built an agent that limits edits to designated files and accepts a patch only after [Dafny](https://github.com/dafny-lang/dafny) verifies the caller and its dependencies together.
- **[Application-level testing](examples/jsonfmt/README.md)** — I tested three AI-generated fixes to the JMESPath library by running the same queries through `jsonfmt` with and without each fix.

## When `[true]` equals `[1]`

`jsonfmt` uses JMESPath to query JSON. When comparing arrays, JMESPath 1.1.0 fell back to Python’s equality rules, where `True == 1`. The app’s own tests missed the bug. A JMESPath contributor’s regression tests exposed it.

| Check in `jsonfmt` | Released library | Each fix |
| --- | ---: | ---: |
| Does `[true]` equal `[1]`? | `true` | `false` |
| Original command-line tests passed | 28/28 | 28/28 |
| Targeted queries answered correctly | 8/29 | **29/29** |

Each fix used a [verified comparison function](examples/jsonfmt/proofs/d1_library.dfy). To isolate its effect, I kept the new function running but substituted the original comparison result. All 21 errors returned.

Run the comparison offline with Python 3.11+ from the repository root.

```sh
python3 -I -S -B examples/jsonfmt/replay.py
```

[Two-file repair example](examples/repair/README.md) · [Tests](tests/README.md)
