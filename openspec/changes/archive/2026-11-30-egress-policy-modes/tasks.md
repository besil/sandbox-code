# Tasks

## 1. Egress helpers

- [x] 1.1 Add allowlist/denylist path helpers, generic read/write/update functions, and mode-aware Squid rendering; verify allowlist and denylist outputs.
- [x] 1.2 Update `detect_features` to report `egress_mode`, active list count, and active list path; verify direct/allowlist/denylist.

## 2. Compose and entrypoint

- [x] 2.1 Replace the `isolated` flag in `ComposeConfig` with proxy mode plus hardened mode; generate the proxy stack for allowlist and denylist.
- [x] 2.2 Pass the egress mode to Squid config generation and the entrypoint; verify apt proxy setup for both list modes.
- [x] 2.3 Keep direct mode on the bridge and ensure no proxy services or egress files are generated.

## 3. Init options and environment

- [x] 3.1 Add `--egress`, `--deny`, and `--hardened`; keep `--isolated` as a deprecated alias for `--hardened --egress allowlist`.
- [x] 3.2 Validate mode/list flag combinations and `--hardened`/`--isolated` credential conflicts before writing files.
- [x] 3.3 Store `SANDBOX_EGRESS_MODE` and `SANDBOX_HARDENED`, create the active list, and update only the active list on `--allow`/`--deny`.

## 4. Runtime and features

- [x] 4.1 Update build/run/status to use the egress mode for auxiliary pulls, warnings, and allowlist/denylist counts.
- [x] 4.2 Update `features` output to show `Egress: direct|allowlist|denylist` and the active list count/path.
- [x] 4.3 Verify empty allowlist blocks all and empty denylist allows all, with warnings.

## 5. Tests

- [x] 5.1 Add tests for allowlist and denylist Squid rendering, list updates, and mode validation.
- [x] 5.2 Add init/compose tests for direct, allowlist, denylist, hardened, and deprecated `--isolated`.
- [x] 5.3 Add features/runtime tests for all three modes.
- [x] 5.4 Run `python3 -m unittest discover tests`.

## 6. Documentation

- [x] 6.1 Update README and AGENTS for `--egress`, `--allow`, `--deny`, `--hardened`, and the `--isolated` alias.
- [x] 6.2 Document denylist trade-offs, empty-list behavior, and mode switching with `--force`.
- [x] 6.3 Archive the change after verification.
