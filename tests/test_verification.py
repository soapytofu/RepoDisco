"""Offline integration tests: fake process only; never launch Dafny here."""

import asyncio
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from repodisco.repository import VerificationOutcome
from subprocess import TimeoutExpired
from repodisco.repository import verify_repository, snapshot_agenda_repository


class RepositoryTests(unittest.TestCase):
    def test_agenda_snapshot_nested_staging_and_evidence(self):
        source = {
            "entry.dfy": b'include "lib/Facts.dfy"\n',
            "lib/Facts.dfy": b"module Facts {}\r\n",
        }

        class Agenda:
            async def get_object(self, path):
                return SimpleNamespace(content=source[path.removeprefix("objects/")])

        files = asyncio.run(
            snapshot_agenda_repository(
                Agenda(), {k: "objects/" + k for k in source}, "entry.dfy"
            )
        )

        def run(command, cwd, **kwargs):
            self.assertIn("--verify-included-files", command)
            self.assertEqual(command[-1], "entry.dfy")
            for name, content in source.items():
                self.assertEqual((Path(cwd) / name).read_bytes(), content)
            return SimpleNamespace(returncode=0, stdout="ok", stderr="")

        with patch("repodisco.repository.subprocess.run", side_effect=run) as process:
            result = verify_repository(files, "entry.dfy")
        self.assertEqual(process.call_count, 1)
        self.assertEqual(result.verification.outcome, VerificationOutcome.SUCCESS)
        self.assertEqual(
            result.evidence["source_sha256"],
            {k: sha256(v).hexdigest() for k, v in source.items()},
        )

    def test_exit_categories_and_no_retry(self):
        for code, category in [
            (4, "proof_failure"),
            (2, "frontend_error"),
            (124, "timeout"),
            (137, "killed"),
            (1, "execution_error"),
        ]:
            with self.subTest(code=code), patch(
                "repodisco.repository.subprocess.run",
                return_value=SimpleNamespace(
                    returncode=code, stdout="0 errors", stderr="detail"
                ),
            ) as process:
                result = verify_repository({"a.dfy": b""}, "a.dfy")
                self.assertEqual(result.evidence["category"], category)
                self.assertNotEqual(result.verification.outcome, VerificationOutcome.SUCCESS)
                self.assertEqual(process.call_count, 1)

    def test_invalid_paths_and_missing_entry_never_execute(self):
        for name in [
            "../a.dfy",
            "/a.dfy",
            "a//b.dfy",
            "./a.dfy",
            "-a.dfy",
            "a\\b.dfy",
            "a.txt",
        ]:
            with self.subTest(name=name), patch(
                "repodisco.repository.subprocess.run"
            ) as process:
                with self.assertRaises(ValueError):
                    verify_repository({name: b""}, name)
                process.assert_not_called()
        with self.assertRaises(ValueError):
            verify_repository({"a.dfy": b""}, "missing.dfy")
        with self.assertRaises(ValueError):
            verify_repository({"a.dfy": b"", "a.dfy/b.dfy": b""}, "a.dfy")

    def test_missing_or_aliased_agenda_source(self):
        class Missing:
            async def get_object(self, path):
                return None

        for paths in [{"a.dfy": "absent"}, {"a.dfy": "same", "b.dfy": "same"}]:
            with self.assertRaises(ValueError):
                asyncio.run(snapshot_agenda_repository(Missing(), paths, "a.dfy"))

    def test_launch_error_is_evidence_not_success(self):
        with patch(
            "repodisco.repository.subprocess.run",
            side_effect=FileNotFoundError("missing Dafny"),
        ):
            result = verify_repository({"a.dfy": b""}, "a.dfy")
        self.assertEqual(result.evidence["category"], "launch_error")
        self.assertIn("missing Dafny", result.verification.stderr)

    def test_timeout_stops_the_attempt(self):
        with patch(
            "repodisco.repository.subprocess.run", side_effect=TimeoutExpired("dafny", 1)
        ) as run:
            result = verify_repository({"A.dfy": b"module A {}"}, "A.dfy", timeout=1)
        self.assertEqual(run.call_args.kwargs["timeout"], 1)
        self.assertEqual(result.evidence["category"], "timeout")
        self.assertEqual(result.verification.status, 124)
        self.assertNotEqual(result.verification.outcome, VerificationOutcome.SUCCESS)
