# Offline tests

Run from the repository root with Python 3.11+ on macOS or Linux.

```sh
python3 -m unittest discover -s tests
```

These tests use saved examples and simulated verifier responses. They cover edits to protected files, failed proofs, stale revisions, request limits and atomic updates. The [two-file repair](../examples/repair/README.md) runs the actual Dafny verifier.

The verification result types follow the [Formal Disco language interface](https://github.com/metareflection/formal-disco/blob/3d9a57fdc3f8d59a2547345dd16a3654fe3eb5a1/language/__init__.py). The [upstream paper](https://arxiv.org/abs/2607.04631) describes the original discovery system.
