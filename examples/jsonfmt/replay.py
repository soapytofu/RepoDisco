"""Run the JMESPath/jsonfmt comparison using only a compatible Python and this folder."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
SCENARIOS = ("release", "d1_library", "d1_consumer_a", "d2_library")


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def typed(value):
    if isinstance(value, bool):
        return ("bool", value)
    if isinstance(value, (int, float)):
        return ("number", value)
    if isinstance(value, list):
        return ("list", [typed(x) for x in value])
    if isinstance(value, dict):
        return ("object", {k: typed(v) for k, v in value.items()})
    return (type(value).__name__, value)


def unpack(root):
    lock = read(HERE / "ASSETS.json")
    assert digest((HERE / "assets.zip").read_bytes()) == lock["archive_sha256"]
    with ZipFile(HERE / "assets.zip") as archive:
        assert sorted(archive.namelist()) == sorted(lock["files"])
        for item in archive.infolist():
            p = PurePosixPath(item.filename)
            assert not p.is_absolute() and ".." not in p.parts
            data = archive.read(item)
            assert digest(data) == lock["files"][item.filename]
            path = root / p
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    # Check that the readable examples match the exact inputs to the replay.
    for variant in SCENARIOS[1:]:
        proof = (HERE / "proofs" / (variant + ".dfy")).read_bytes()
        assert proof == (root / "variants" / variant / "Feature.dfy").read_bytes()
    return lock["archive_sha256"]


def trace_inputs(assets):
    """Read the contributor's actual search arguments and expected results in source order."""
    from unittest.mock import patch

    sys.path[:0] = [str(assets / "contributor"), str(assets / "lib")]
    import jmespath
    from tests import test_search

    assert Path(test_search.__file__).resolve() == assets / "contributor/tests/test_search.py"
    rows = []

    def capture(args, expected):
        query, given = args
        rows.append(
            {"id": f"r{len(rows)+1:02d}", "given": given, "query": query, "expected": expected}
        )

    methods = read(HERE / "SOURCES.json")["contributor"]["selected_methods"]
    with patch.object(jmespath, "search", side_effect=lambda query, given: (query, given)):
        for method in methods:
            classname, name = method.split(".")
            case = getattr(test_search, classname)(name)
            with patch.object(case, "assertEqual", side_effect=capture), patch.object(
                case, "assertFalse", side_effect=lambda args: capture(args, False)
            ), patch.object(case, "assertTrue", side_effect=lambda args: capture(args, True)):
                getattr(case, name)()
    assert len(rows) == 29 and json.dumps(rows, sort_keys=True) == json.dumps(
        read(assets / "contributor/cases.json"), sort_keys=True
    )
    print(len(rows))


def launch_worker(config):
    cfg = read(config)

    def block_network(action, args):
        if action in ("socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto"):
            raise RuntimeError("The offline replay attempted a network operation")

    sys.addaudithook(block_network)
    sys.path.insert(0, cfg["pinned_dependencies"])
    import yaml

    assert not yaml.__with_libyaml__
    import pytest, iniconfig, packaging, pluggy

    for module in (yaml, pytest, iniconfig, packaging, pluggy):
        assert Path(module.__file__).resolve().is_relative_to(Path(cfg["pinned_dependencies"]))
    sys.argv = [cfg["binding_launcher"], str(config)]
    runpy.run_path(cfg["binding_launcher"], run_name="__main__")


def invoke(assets, variant, battery, mode):
    with tempfile.TemporaryDirectory(prefix="jmespath-native-") as dirname:
        root = Path(dirname).resolve()
        shutil.copytree(assets / "app", root / "app")
        shutil.copytree(assets / "lib", root / "lib")
        generated = root / "generated"
        compiled = None
        if variant != "release":
            src = assets / "variants" / variant
            shutil.copyfile(src / "visitor.py", root / "lib/jmespath/visitor.py")
            shutil.copytree(src / "generated", generated)
            compiled = digest((generated / "RepoDiscoFeature.py").read_bytes())
        else:
            generated.mkdir()
        inputs = assets / "contributor/cases.json"
        if battery == "contributor":
            shutil.copyfile(inputs, root / "cases.json")
        deps = str(assets / "deps")
        cfg = {
            "project": "jsonfmt",
            "temp": str(root),
            "pinned_dependencies": deps,
            "wheels": deps,
            "dependencies": deps,
            "app": str(root / "app"),
            "compiled": compiled,
            "mode": mode,
            "binding_launcher": str(assets / "observers/bind.py"),
            "observer": str(assets / f"observers/{battery}.py"),
        }
        config = root / "config.json"
        save(config, cfg)
        env = {
            "HOME": str(root),
            "TMPDIR": str(root),
            "TEMP": str(root),
            "TMP": str(root),
            "PATH": os.defpath,
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "LC_ALL": "C",
            "TZ": "UTC",
        }
        for key in ("SystemRoot", "COMSPEC"):
            if key in os.environ:
                env[key] = os.environ[key]
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                str(HERE / "replay.py"),
                "--worker",
                str(config),
            ],
            env=env,
            cwd=root / "app",
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode:
            raise RuntimeError(
                f"{variant}/{battery}/{mode} returned {proc.returncode}\n{proc.stdout[-5000:]}\n{proc.stderr[-2400:]}"
            )
        bindings = read(root / "runtime-bindings.json")
        assert set(bindings) == {
            "jsonfmt",
            "jmespath",
            "pyperclip",
            "jsonpath_ng",
            "yaml",
            "pygments",
            "toml",
            "defusedxml",
        }
        for staged in ("app/jsonfmt", "lib/jmespath", "generated"):
            for path in (root / staged).rglob("*.py"):
                rel = path.relative_to(root)
                expected = assets / rel
                if variant != "release" and rel == Path("lib/jmespath/visitor.py"):
                    expected = assets / "variants" / variant / "visitor.py"
                elif rel.parts[0] == "generated":
                    expected = assets / "variants" / variant / rel
                assert path.read_bytes() == expected.read_bytes()
        assert (root / "app/test/test_jsonfmt.py").read_bytes() == (
            assets / "app/test/test_jsonfmt.py"
        ).read_bytes()
        events = [json.loads(row) for row in (root / "events.jsonl").read_text().splitlines()]
        if battery == "contributor":
            answers = read(root / "answers.json")
            cases = read(inputs)
            assert len(cases) == len(answers) == 29 and set(answers) == {c["id"] for c in cases}
            values = {k: v["value"] for k, v in answers.items()}
            correct = [c["id"] for c in cases if typed(values[c["id"]]) == typed(c["expected"])]
            return {
                "answers": values,
                "correct": correct,
                "events": dict(Counter(e["event"] for e in events)),
                "replaced": sum(e.get("replaced", False) for e in events),
                "bindings": bindings,
            }
        cases = read(root / "cases.json")
        assert len(cases) == 28 and all(
            v["phase"] == "call" and v["status"] == "passed" for v in cases.values()
        )
        calls = [e for e in events if e["event"] == "call" and e["production"]]
        normalized = {
            k: digest(json.dumps([v["normalized_stdout"], v["normalized_stderr"]]).encode())
            for k, v in cases.items()
        }
        raw = {k: [v["stdout"], v["stderr"]] for k, v in cases.items()}
        return {
            "cases": sorted(cases),
            "normalized": normalized,
            "raw": raw,
            "bindings": bindings,
            "operations": dict(Counter(e["op"] for e in calls)),
            "using_cases": sorted({e["case"] for e in calls}),
            "compiled_search_cases": sorted(
                {e["case"] for e in calls if e["op"] == "compiled_search"}
            ),
            "container_equality": sum(e.get("containers", False) for e in calls),
        }


def prove(assets, executable):
    version = subprocess.check_output([executable, "--version"], text=True).strip()
    assert version == "4.9.1+452c307284e1511e5c2d10b9615f4c9c15f010e2", version
    report = {}
    for variant in SCENARIOS[1:]:
        src = assets / "variants" / variant
        with tempfile.TemporaryDirectory(prefix="jmespath-dafny-") as temp:
            folder = Path(temp)
            shutil.copyfile(src / "Feature.dfy", folder / "Feature.dfy")
            flags = [
                "--cores",
                "1",
                "--resource-limit",
                "3000000",
                "--verification-time-limit",
                "45",
            ]
            cmd = [
                executable,
                "build",
                "--target",
                "py",
                *flags,
                "--output",
                "verified",
                "Feature.dfy",
            ]
            env = dict(
                os.environ,
                PYTHONPYCACHEPREFIX=str(folder / "bytecode"),
                PATH=str(Path(sys.executable).parent) + os.pathsep + os.defpath,
                DOTNET_CLI_TELEMETRY_OPTOUT="1",
            )
            proc = subprocess.run(
                cmd, env=env, cwd=folder, capture_output=True, timeout=180, text=True
            )
            count = re.search(r"\b([1-9]\d*) verified, 0 errors\b", proc.stdout)
            if proc.returncode or not count:
                raise RuntimeError(
                    f"{variant} could not verify/compile\n{proc.stdout}\n{proc.stderr}"
                )
            expected = {
                p.relative_to(src / "generated"): digest(p.read_bytes())
                for p in (src / "generated").rglob("*.py")
            }
            actual = {
                p.relative_to(folder / "verified-py"): digest(p.read_bytes())
                for p in (folder / "verified-py").rglob("*.py")
            }
            assert actual == expected and len(actual) == 5
            report[variant] = {
                "verified": int(count[1]),
                "matching_generated_modules": len(actual),
            }
    return {"version": version, "candidates": report}


def replay(output, dafny):
    assert (3, 11) <= sys.version_info[:2], "jsonfmt requires Python 3.11 or later"
    expected = read(HERE / "EXPECTED.json")["outcomes"]
    with tempfile.TemporaryDirectory(prefix="jmespath-inputs-") as dirname:
        assets = Path(dirname).resolve()
        fingerprint = unpack(assets)
        checked = subprocess.check_output(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                str(HERE / "replay.py"),
                "--trace-inputs",
                str(assets),
            ],
            text=True,
            timeout=30,
        )
        assert checked.strip() == "29"
        all_runs = {}
        report = {}
        original = []
        for name in SCENARIOS:
            intact_mode = "release" if name == "release" else "dafny"
            conditions = [("ordinary", intact_mode), ("contributor", intact_mode)]
            if name != "release":
                conditions.extend(
                    [("contributor", "neutral"), ("contributor", "release-return")]
                )
            for battery, mode in conditions:
                runs = [invoke(assets, name, battery, mode) for _ in range(2)]
                key = "/".join([name, battery, mode])
                if battery == "ordinary":
                    assert {k: v for k, v in runs[0].items() if k != "raw"} == {
                        k: v for k, v in runs[1].items() if k != "raw"
                    }
                    original.extend(runs)
                else:
                    assert runs[0] == runs[1]
                all_runs[key] = runs
            tests = all_runs[f"{name}/ordinary/{intact_mode}"][0]
            direct = all_runs[f"{name}/contributor/{intact_mode}"][0]
            base = all_runs["release/contributor/release"][0]
            row = {
                "original_tests": {
                    "cases": len(tests["cases"]),
                    "operations": tests["operations"],
                    "distinct_using_cases": len(tests["using_cases"]),
                    "compiled_search_cases": len(tests["compiled_search_cases"]),
                    "container_equality": tests["container_equality"],
                },
                "contributor_correct": len(direct["correct"]),
                "contributor_events": direct["events"],
            }
            if name != "release":
                forwarded = all_runs[f"{name}/contributor/neutral"][0]
                restored = all_runs[f"{name}/contributor/release-return"][0]
                assert typed(forwarded["answers"]) == typed(direct["answers"]) and typed(
                    restored["answers"]
                ) == typed(base["answers"])
                assert (
                    forwarded["replaced"] == 0
                    and forwarded["events"]["eligible_substitution"]
                    == restored["replaced"]
                    == 21
                )
                assert (
                    forwarded["events"]["helper"]
                    == restored["events"]["helper"]
                    == direct["events"]["helper"]
                )
                row.update(
                    corrected=len(set(direct["correct"]) - set(base["correct"])),
                    regressed=len(set(base["correct"]) - set(direct["correct"])),
                    return_substitutions=restored["replaced"],
                    reverted_correct=len(restored["correct"]),
                )
            assert row == expected[name], (name, row, expected[name])
            report[name] = row
            print(
                name,
                "original CLI tests",
                row["original_tests"]["cases"],
                "correct contributor outputs",
                row["contributor_correct"],
                flush=True,
            )
        matches = {
            field: sum(
                all(run[field][c] == original[0][field][c] for run in original)
                for c in original[0]["cases"]
            )
            for field in ("raw", "normalized")
        }
        assert matches["normalized"] == 28
        result = {
            "python": platform.python_version(),
            "platform": platform.system() + "-" + platform.machine(),
            "asset_archive_sha256": fingerprint,
            "processes": sum(map(len, all_runs.values())),
            "case_captures_matching": matches,
            "contributor_inputs_checked_against_original_methods": int(checked),
            "results": report,
            "proof_rebuild": prove(assets, dafny) if dafny else None,
            "runs": all_runs,
        }
    if output:
        save(output, result)
    print("Reproduced all", result["processes"], "independent native processes.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so the replay checks are enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Save per-process, per-case results as JSON."
    )
    parser.add_argument(
        "--dafny",
        help="Optionally reverify and rebuild all five generated modules per candidate with Dafny 4.9.1.",
    )
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--trace-inputs", type=Path, help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.worker:
        launch_worker(options.worker)
    elif options.trace_inputs:
        trace_inputs(options.trace_inputs)
    else:
        replay(options.output, options.dafny)
