# Tasks

## 1. CLI argument surface

- [x] 1.1 Add `-d`/`--detach` to the `run` subparser; verify parser tests cover `-d` and `--detach` in `tests/test_cli_helpers.py`
- [x] 1.2 Update the `run` subcommand description/help to state that startup follows logs by default and `-d` returns after startup; verify `run --help` shows `-d`/`--detach`
- [x] 1.3 Remove the `--foreground`/`-f` argument and the mutually exclusive group from the `run` subparser; verify `run --help` no longer lists them
- [x] 1.4 Remove the `--no-wait` argument from the `run` subparser; verify `run --help` no longer lists it

## 2. Run lifecycle

- [x] 2.1 Refactor `runtime.cmd_run` so the shared startup path prints connection details once, then follows `docker compose logs -f` unless detach was requested; verify a runtime test asserts `up -d --wait` is followed by `logs -f` by default
- [x] 2.2 Implement the `-d`/`--detach` path so it starts, waits for health, prints details, and returns without calling the log follower; verify a runtime test asserts no `logs` command is issued
- [x] 2.3 Remove the `--no-wait` branch from `cmd_run` so both modes run `up -d --wait --remove-orphans`, poll `/api/info`, and honour `--timeout`; verify runtime tests no longer reference `no_wait`
- [x] 2.4 Catch `KeyboardInterrupt` around startup and log following, run `docker compose stop`, and return 0; verify a runtime test asserts the `stop` command, exit code, and hint
- [x] 2.5 Update `tests/test_runtime.py` argument helpers and run tests: drop `no_wait`/`foreground`, replace the no-wait tests with default-path and detached-path coverage, and keep health-failure and global-env refresh cases; verify `python3 -m unittest tests.test_runtime` passes

## 3. Documentation

- [x] 3.1 Update `print_connection` output so attached mode shows a Ctrl-C-stops hint and detached mode keeps the existing log/stop commands; verify the runtime output assertions in `tests/test_runtime.py` cover both modes
- [x] 3.2 Update `README.md` quick start, example output, and command table to show the attached default and `run -d` for background use; verify every documented `run` invocation matches the implemented flags
- [x] 3.3 Update `AGENTS.md` architecture notes and command table for the attached default and `-d`, removing `--foreground`/`-f` and `--no-wait`; verify the documented behavior matches the spec delta
- [x] 3.4 Update `tests/test_cli_helpers.py` to reject `--foreground`, `-f`, and `--no-wait` and to remove the legacy-foreground tests

## 4. Integration verification

- [x] 4.1 Run `python3 -m unittest discover tests` and confirm the full suite passes
- [x] 4.2 Run `python3 -m unittest discover tests` after the removals and confirm the full suite passes
- [ ] 4.3 Manually verify `sandbox-code run` prints connection details and streams logs, Ctrl-C stops the stack (`status` reports stopped/unhealthy), and `sandbox-code run -d` returns while the stack stays up
- [x] 4.4 Manually verify `sandbox-code run -f`, `run --foreground`, and `run --no-wait` exit 2 without starting Docker

## Workflow follow-up

- Archive the change after review and verification.
