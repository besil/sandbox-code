# Proposal

## Why

The current egress proxy is allowlist-only and is enabled through `--isolated`.
That profile is useful for strict isolation, but it cannot express the other
common policy: “allow everything except these domains”. `--isolated` has become
a misleading name for one specific egress policy.

The sandbox should support both allowlist and denylist modes as explicit
choices, independent of the network/hardening profile.

## What Changes

- **BREAKING** Replace `--isolated` as the egress-policy selector with an
  explicit `--egress` mode:
  - `direct` — current default bridge; no Squid proxy.
  - `allowlist` — internal network + Squid + port-forwarder; only `--allow`
    domains pass; an empty list blocks all.
  - `denylist` — the same proxy stack; `--deny` domains are blocked and
    everything else is allowed; an empty list allows all and warns.
- `--allow` and `--deny` are mode-specific and mutually exclusive:
  - `--egress allowlist --allow DOMAIN`
  - `--egress denylist --deny DOMAIN`
- The proxy stack (internal network, Squid, port-forwarder) is generated for
  both list modes. Only `direct` uses the existing bridge/publication model.
- Squid configuration becomes mode-aware:
  - allowlist: `acl allowed` → allow listed → deny all
  - denylist: `acl blocked` → deny blocked → allow all
- Egress files are project-local:
  - `.sandbox-code/allowlist.txt`
  - `.sandbox-code/denylist.txt`
  - the active mode is stored in `.env` as `SANDBOX_EGRESS_MODE`.
- `sandbox-code features` reports the mode, list count, and list path.
- Hostnames use Squid `dstdomain`; a leading dot matches subdomains. CIDR/IP
  denylist support uses a `dst` ACL.
- Both modes log to the Squid access log.
- Retain the non-egress hardening that `--isolated` currently provides
  (read-only config, resource limits, no SSH/GitHub) under explicit flags or a
  `--hardened` preset; `--isolated` becomes a deprecated alias for
  `--egress allowlist` for one release, or is removed.

## Capabilities

### New Capabilities

- `egress-policy`: Explicit allowlist, denylist, and direct modes; Squid
  rendering, list semantics, validation, warnings, and feature reporting.

### Modified Capabilities

- `network-isolation`: Decouple the proxy topology from a single allowlist
  policy; support allowlist and denylist modes.
- `project-compose`: Generate the proxy stack for both list modes; add list
  files and `SANDBOX_EGRESS_MODE`.
- `sandbox-cli`: Add `--egress`, `--deny`, and mode-aware `--allow`; report the
  mode in `features`; deprecate or remove `--isolated`.

## Open Questions

- Remove `--isolated` entirely, or keep it as a deprecated alias for
  `--egress allowlist`?
- Should the hardening parts of `--isolated` become a `--hardened` preset, or
  stay as explicit flags (`--config-ro`, resource limits, no SSH/GitHub)?
- Should `--allow` and `--deny` be rejected together, or should the mode simply
  select which one applies?
- Denylist empty semantics: allow all with a warning (recommended) or block all?
- Support CIDR/IP entries in both modes, or only hostnames?
- Should denylist mode use the internal network + proxy stack, or a direct
  connection with a host-side proxy?
- How does each egress mode interact with the host-project Compose integration
  (`compose-dev-integration`), where the agent also needs the project network?
- What should `features` show for `direct` mode: no list, or the inherited
  bridge configuration?

## Impact

- **Code:** `sandboxcode/helpers.py` (`render_squid_conf`, list handling),
  `compose.py` (proxy stack), `init_cmd.py` (flags/env), `runtime.py`
  (`features`), `cli.py` (flags).
- **Compose:** proxy stack for both list modes; `.sandbox-code` egress files.
- **Tests:** Squid config for both modes, empty-list behavior, flag conflicts,
  `features` output, isolated-to-mode migration.
- **Docs/specs:** README, AGENTS, `network-isolation`, `project-compose`,
  `sandbox-cli`.
- **Security:** denylist mode allows all unlisted destinations and is weaker
  than allowlist mode; it must be documented as a policy choice, not isolation.
- **Compatibility:** existing `--isolated` projects need re-init; if
  `--isolated` is kept as an alias, it maps to `--egress allowlist`.
