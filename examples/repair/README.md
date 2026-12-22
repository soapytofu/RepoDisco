# Repair across two files

[Arithmetic.dfy](Arithmetic.dfy) promises to add one, but its implementation subtracts one. [Client.dfy](Client.dfy) calls it twice. Checking the client alone can succeed because Dafny trusts the imported contract. Checking both files exposes the broken implementation.

With Python 3.11+ and Dafny 4 on your `PATH`, run this from the repository root on macOS or Linux.

```sh
python3 -m examples.repair
```

The [example](__main__.py) replays a [saved model edit](fixed/Arithmetic.dfy) through the repair agent. It makes no model calls. The agent checks the original files, applies a [task-specific edit rule](guard.py) and verifies the candidate with `--verify-included-files`. Only a successful verification can replace the current revision. The example checks that the client stays byte-for-byte unchanged.

The [agent](../../repodisco/agent.py) takes a request budget, a decoder and edit rules supplied by the caller. Run it on trusted files. It uses temporary directories for verification and POSIX file locks for local revision updates.
