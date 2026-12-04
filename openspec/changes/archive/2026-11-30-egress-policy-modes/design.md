# Design

## Context

The proxy stack currently implements one policy: allowlist. `--isolated` both
enables the proxy and selects that policy. The change separates egress policy
from hardening and adds a denylist mode.

## Goals / Non-Goals

**Goals:**

- `direct`, `allowlist`, and `denylist` egress modes.
- Mode-specific project-local list files and Squid configs.
- `--allow` / `--deny` flags with strict validation.
- A `--hardened` preset; `--isolated` as a deprecated alias.
- `features` reports the mode and active list.

**Non-Goals:**

- CIDR/IP list support in this change; lists are hostnames.
- TLS interception or content inspection.
- Host-level firewall changes.
- Dynamic ports.
- Client management.

## Decisions

### Egress mode is an explicit init option

`--egress direct|allowlist|denylist`, default `direct`. `direct` keeps the
single-service bridge stack. Both list modes generate the internal network,
Squid, and port-forwarder.

### Mode-specific lists

- allowlist: `.sandbox-code/allowlist.txt`
- denylist: `.sandbox-code/denylist.txt`
- mode: `SANDBOX_EGRESS_MODE` in `.env`

`--allow` only works with allowlist; `--deny` only with denylist. `--egress
direct` rejects both. Switching mode requires `--force`.

### Squid policy

- allowlist: `acl allowed dstdomain ...`; allow listed; `deny all`.
- denylist: `acl blocked dstdomain ...`; deny blocked; `allow all`.
- CONNECT limited to 443/safe ports; decisions logged.
- Hostnames only; leading dot matches subdomains.

### Hardening is separate

`--hardened` sets read-only config, resource limits, no SSH/GitHub, and
isolated gateway mode for proxy stacks. `--isolated` is a deprecated alias for
`--hardened --egress allowlist`; it rejects `--egress` and `--deny`, and may
carry `--allow`.

### Empty lists are explicit

- Empty allowlist: all egress blocked; warn.
- Empty denylist: all egress allowed; warn.
- `init`/`run` warn; `features` shows the count.

## Risks / Trade-offs

- Denylist is weaker than allowlist; document it as a policy, not isolation.
- Existing `--isolated` projects need re-init; alias maps to allowlist.
- Squid config errors block egress; `build` validates and logs.
- Domain-only lists cannot block raw IPs; deferred.
- The host-project integration must account for proxy modes separately.

## Migration Plan

1. Re-init existing isolated projects with `--isolated` (alias) or explicit
   `--hardened --egress allowlist`.
2. Recreate the container so the new proxy/env is applied.
3. Add denylist projects with `--egress denylist --deny`.
4. Roll back by re-initializing with `--egress allowlist` or `--egress direct`.

## Open Questions

None blocking. CIDR/IP support, a denylist UI, and per-mode integration with
the host-project Compose change are future work.
