# Tasks

## 1. Code

- [x] 1.1 Remove `--isolated` from the `init` parser.
- [x] 1.2 Remove `args.isolated` handling, the deprecation warning, and alias branches from `init_cmd`.
- [x] 1.3 Stop writing `SANDBOX_ISOLATED`; keep legacy detection fallbacks.

## 2. Tests

- [x] 2.1 Replace `isolated=True` test cases with `egress="allowlist"` and `hardened=True`.
- [x] 2.2 Add a parser test that `--isolated` is rejected.
- [x] 2.3 Run `python3 -m unittest discover tests`.

## 3. Docs and specs

- [x] 3.1 Remove the alias from README and AGENTS and update stale isolated-mode wording.
- [x] 3.2 Update the affected specs and archive the change after verification.
