"""Replay a saved model edit and verify both modules with the local Dafny CLI."""

from pathlib import Path
import tempfile
import time

from repodisco.agent import RevisionStore, repair
from repodisco.budget import RequestGate
from .guard import validate_candidate

HERE = Path(__file__).resolve().parent


def main():
    files = {name: (HERE / name).read_bytes() for name in ("Arithmetic.dfy", "Client.dfy")}
    manifest = {
        "task_id": "increment",
        "entry": "Client.dfy",
        "editable": ["Arithmetic.dfy"],
        "dependencies": {"Client.dfy": ["Arithmetic.dfy"], "Arithmetic.dfy": []},
    }

    def saved_edit(prompt):
        # Replay the original answer only against the input it was written for.
        if prompt["files"] != {name: body.decode() for name, body in files.items()}:
            raise ValueError("Unexpected repair input")
        return {"Arithmetic.dfy": (HERE / "fixed" / "Arithmetic.dfy").read_text()}

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        store = RevisionStore.create(root / "revisions", files, manifest)
        gate = RequestGate(root / "requests", 1, time.time() + 120, saved_edit)
        attempts = repair(
            store,
            gate,
            decode=lambda answer, base: {name: body.encode() for name, body in answer.items()},
            guards={"Arithmetic.dfy": lambda before, after: validate_candidate(after.decode())},
            attempt_limit=1,
        )
        if attempts[-1]["outcome"] != "SUCCESS":
            raise SystemExit(f"Replay stopped: {attempts[-1]}. Check that Dafny 4 is on PATH.")
        after = store.snapshot().files
        if after["Client.dfy"] != files["Client.dfy"]:
            raise RuntimeError("The protected client changed.")
        print("Dafny rejected the original implementation and verified the repair.")
        print("Arithmetic.dfy   y := x - 1;  ->  y := x + 1;")
        print("Client.dfy       unchanged")


if __name__ == "__main__":
    main()
