# RepoDisco

RepoDisco tests whether a formally verified library patch fixes a bug users see in a real application. The `jsonfmt` tool passed all 28 of its command-line tests but answered only **8 of 29** targeted queries correctly. With each of three AI-generated library patches, it answered **all 29** correctly.

## What I added

[Formal Disco](https://github.com/metareflection/formal-disco#overview) uses language models and verifier feedback to generate, repair, and extend programs. Its [repair worker](https://github.com/metareflection/formal-disco/blob/3d9a57fdc3f8d59a2547345dd16a3654fe3eb5a1/worker/llm_fixer.py#L59-L118) edits one file at a time.

- **[Multi-file repair](repodisco/agent.py)** — I built an agent that restricts which files a model can edit and verifies each proposed fix together with the code that depends on it.
- **[Application-level testing](examples/jsonfmt/README.md)** — I ran the same queries through `jsonfmt` with and without each JMESPath patch, then isolated the change responsible for the corrected answers.

## How multi-file repair works

In the [two-file example](examples/repair/README.md), [`Increment`](examples/repair/Arithmetic.dfy) promises to add one but subtracts one. When [Dafny](https://github.com/dafny-lang/dafny) checks the caller alone, it trusts that promise and proves that [`IncrementTwice`](examples/repair/Client.dfy) adds two.

1. The agent asks Dafny to check both files together. This exposes the broken implementation.
2. The agent gives the model both files and Dafny’s feedback. An [edit rule](examples/repair/guard.py) limits changes to the body of `Increment`, preserving its contract.
3. The agent accepts the [one-line fix](examples/repair/fixed/Arithmetic.dfy) only after both files verify. The caller stays unchanged.

## When `[true]` equals `[1]`

`jsonfmt` uses JMESPath to query JSON. When comparing arrays, JMESPath 1.1.0 fell back to Python’s equality rules, where `True == 1`. A JMESPath contributor’s regression tests supplied 29 queries that exercise this behavior.

Dafny verified each of the [three comparison functions](examples/jsonfmt/proofs) against its specification. I then ran the compiled Python code inside JMESPath to measure what changed for `jsonfmt` users.

| Check in `jsonfmt` | Released library | Each fix |
| --- | ---: | ---: |
| Does `[true]` equal `[1]`? | `true` | `false` |
| Original command-line tests passed | 28/28 | 28/28 |
| Targeted queries answered correctly | 8/29 | **29/29** |

To isolate the effect of the fix, I kept the new function running but substituted the original comparison result. All 21 errors returned.

## Quick start

Run either example from the repository root with Python 3.11+. Both work offline without an API key.

**Replay the `jsonfmt` experiment.** The repository includes the application, dependencies, and compiled fixes.

```sh
python3 -I -S -B examples/jsonfmt/replay.py
```

**Replay the two-file repair.** On macOS or Linux, put Dafny 4 on your `PATH`. The agent replays a saved model edit and runs the verifier locally.

```sh
python3 -m examples.repair
```

[Verify the three proofs](examples/jsonfmt/README.md#verify-the-proofs) · [Run the tests](tests/README.md)
