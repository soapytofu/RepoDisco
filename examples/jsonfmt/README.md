# JSON equality through a real command-line tool

[jsonfmt 0.2.8](https://github.com/seamile/jsonfmt/tree/4e136d2452783d94aa66ebe2000a187f75c91be5) passes queries to [JMESPath](https://pypi.org/project/jmespath/1.1.0/). The query `a == b` on this input should return `false`.

```json
{"a": [true], "b": [1]}
```

JMESPath handled the distinction between booleans and numbers at the top level. Inside containers, Python’s comparison rules took over. The three agent-generated fixes implement a recursive comparison in Dafny and use its compiled Python code inside JMESPath.

## Replay

From the repository root, run the following command with Python 3.11 or newer. It needs no network, package installation or API key.

```sh
python3 -I -S -B examples/jsonfmt/replay.py --output run.json
```

The runner checks the [input hashes](ASSETS.json), extracts the dependencies to a temporary directory and runs each condition twice in fresh processes. It checks both the JSON types and the values of the answers.

- **Original tests.** All 28 CLI tests pass with the release and with each fix. None exercise container equality.
- **Targeted queries.** Three [contributor tests](https://github.com/jmespath/jmespath.py/blob/4e63e2229a45e6b0adf58dd97fd383837b096e7f/tests/test_search.py) supply 29 queries. The release answers 8 correctly. Each patch answers all 29 correctly.
- **Control.** The new function still runs, but the test harness substitutes the release’s result wherever the two disagree. All 21 errors return.

These queries target one known defect. They show what the fix changes for these inputs. They do not measure how often users encounter it.

## Verify the proofs

Read the [first library-only solution](proofs/d1_library.dfy), [solution with a consumer example](proofs/d1_consumer_a.dfy) and [second library-only solution](proofs/d2_library.dfy). Dafny checks each implementation against its own specification. Running the CLI separately checks the integration.

To verify and recompile all three solutions, install [Dafny 4.9.1](https://github.com/dafny-lang/dafny/releases/tag/v4.9.1) and pass the absolute path to its executable.

```sh
python3 -I -S -B examples/jsonfmt/replay.py --dafny /absolute/path/to/dafny
```

The runner compares all 15 rebuilt Python files byte for byte with the versions in the replay. [Source versions](SOURCES.json) and [expected outcomes](EXPECTED.json) accompany the [runner](replay.py). The offline bundle includes the upstream application, contributor tests, libraries and their license notices.
