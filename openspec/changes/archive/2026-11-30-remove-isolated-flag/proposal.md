# Proposal

## Why

`--isolated` was kept as a deprecated alias for `--hardened --egress allowlist`.
The explicit `--egress` and `--hardened` flags now cover every use case, so the
alias adds ambiguity and keeps stale "isolated mode" language in the CLI, specs,
and docs.

## What Changes

- **BREAKING** Remove `--isolated` from `init`.
- Passing `--isolated` becomes an unknown-argument error before any file is
  written.
- Remove the alias handling, warning, and `args.isolated` branches.
- Keep reading legacy `SANDBOX_ISOLATED=1` in `.env` as an allowlist inference
  for projects created before `SANDBOX_EGRESS_MODE` existed; this is detection
  only and is not exposed as a flag.
- Stop writing `SANDBOX_ISOLATED` in new `.env` files.
- Replace remaining "isolated mode/profile" wording in specs and docs with
  `--egress allowlist|denylist`, `--hardened`, and legacy detection where
  relevant.

## Capabilities

### Modified Capabilities

- `sandbox-cli`: Remove the deprecated `--isolated` option; reject it as an
  unknown argument.
- `project-compose`: Remove `--isolated` from the init option list.
- `egress-policy`: Remove the alias requirement; hardening is selected with
  `--hardened`.
- `network-isolation`: Credential exclusion applies to `--hardened` only.
- `opencode-runtime`: Read-only config applies with `--config-ro` or
  `--hardened`.

## Impact

- **Code:** `sandboxcode/cli.py`, `sandboxcode/init_cmd.py`.
- **Tests:** replace `isolated=True` cases with `egress="allowlist"` and
  `hardened=True`; add a parser rejection test for `--isolated`.
- **Docs:** README and AGENTS.
- **Compatibility:** existing scripts using `--isolated` must switch to
  `--hardened --egress allowlist`. Legacy projects keep working through the
  `.env` fallback.
