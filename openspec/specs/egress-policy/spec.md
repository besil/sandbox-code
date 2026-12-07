# egress-policy Specification

## Purpose

Defines the sandbox egress policy modes and the allowlist/denylist behavior enforced by the Squid proxy.

## Requirements

### Requirement: Egress modes
`init` SHALL support `--egress direct`, `--egress allowlist`, `--egress denylist`, and `--egress internet-only`. `direct` SHALL use the bridge network without a proxy. `allowlist`, `denylist`, and `internet-only` SHALL generate the internal network, Squid egress proxy, and (unless `--no-publish`) the port-forwarder. The default mode SHALL be `direct`.

#### Scenario: Direct mode
- **WHEN** `init` runs without `--egress`
- **THEN** no proxy services are generated and the bridge/publication model is used

#### Scenario: Proxy mode
- **WHEN** the user passes `--egress allowlist`, `--egress denylist`, or `--egress internet-only`
- **THEN** the stack contains `egress-proxy` and `opencode` has no direct egress

#### Scenario: TUI-only proxy mode
- **WHEN** the user passes `--no-publish` with a proxy mode
- **THEN** `port-forward` is omitted and the in-container TUI uses loopback

### Requirement: Allowlist semantics
In allowlist mode, the proxy SHALL allow only domains in `.sandbox-code/allowlist.txt` and MUST deny all other requests. An empty allowlist SHALL block all egress.

#### Scenario: Allowed domain
- **WHEN** the agent requests a domain in the allowlist
- **THEN** the proxy forwards the request and logs it

#### Scenario: Unlisted domain
- **WHEN** the agent requests a domain not in the allowlist
- **THEN** the proxy denies the request and logs the denial

#### Scenario: Empty allowlist
- **WHEN** allowlist mode starts with no domains
- **THEN** all egress is denied and `init`/`run` warn

### Requirement: Denylist semantics
In denylist mode, the proxy SHALL deny domains in `.sandbox-code/denylist.txt` and MUST allow all other requests. An empty denylist SHALL allow all egress and warn.

#### Scenario: Blocked domain
- **WHEN** the agent requests a domain in the denylist
- **THEN** the proxy denies the request and logs the denial

#### Scenario: Unlisted domain
- **WHEN** the agent requests a domain not in the denylist
- **THEN** the proxy forwards the request

#### Scenario: Empty denylist
- **WHEN** denylist mode starts with no domains
- **THEN** all egress is allowed and `init`/`run` warn

### Requirement: Internet-only semantics
In `internet-only` mode, the proxy SHALL allow public HTTP/HTTPS and MUST deny
private, link-local, loopback, CGNAT/Tailscale, multicast and reserved networks
via ACLs. It SHALL NOT use a domain list. `--allow` and `--deny` SHALL be
rejected in this mode.

#### Scenario: Public destination
- **WHEN** the agent requests a public HTTP/HTTPS destination
- **THEN** the proxy forwards the request

#### Scenario: Private destination
- **WHEN** the agent requests `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, or `100.64.0.0/10`
- **THEN** the proxy denies the request

#### Scenario: IPv6 private destination
- **WHEN** the agent requests an IPv6 ULA, link-local, or loopback destination
- **THEN** the proxy denies the request

### Requirement: List flags and files
`--allow` SHALL be valid only with allowlist mode; `--deny` SHALL be valid only
with denylist mode. `--allow` and `--deny` MUST be rejected with `direct` or
`internet-only`. The mode SHALL be stored as `SANDBOX_EGRESS_MODE`, and the
active list SHALL be project-local. `init --allow` or `--deny` on an existing
matching project SHALL update only the active list. Changing mode SHALL require
`--force`.

#### Scenario: Allowlist flags
- **WHEN** the user passes `--egress allowlist --allow api.example.com`
- **THEN** `.sandbox-code/allowlist.txt` contains the domain

#### Scenario: Denylist flags
- **WHEN** the user passes `--egress denylist --deny bad.example.com`
- **THEN** `.sandbox-code/denylist.txt` contains the domain

#### Scenario: Invalid flag combination
- **WHEN** the user mixes `--allow` with denylist mode or `--deny` with allowlist mode
- **THEN** `init` exits non-zero before writing files

#### Scenario: Mode change
- **WHEN** the user changes `--egress` on an existing project without `--force`
- **THEN** `init` refuses to overwrite the stack

### Requirement: Squid policy rendering
The generated Squid configuration SHALL enforce the selected mode. Allowlist mode SHALL use `acl allowed` with a final deny. Denylist mode SHALL use `acl blocked` with a final allow. CONNECT SHALL be limited to port 443 and safe ports, and decisions SHALL be logged.

#### Scenario: Allowlist rendering
- **WHEN** allowlist mode is generated
- **THEN** `squid.conf` allows the listed domains and ends with `http_access deny all`

#### Scenario: Denylist rendering
- **WHEN** denylist mode is generated
- **THEN** `squid.conf` denies the blocked domains and ends with `http_access allow all`

### Requirement: Egress feature reporting
`sandbox-code features` SHALL report the egress mode, the active list count, and the active list path. `direct` mode SHALL report that no proxy list is active.

#### Scenario: Proxy mode features
- **WHEN** the project uses allowlist or denylist mode
- **THEN** `features` prints the mode and list count/path

#### Scenario: Direct mode features
- **WHEN** the project uses direct mode
- **THEN** `features` prints `Egress: direct` and no active proxy list

### Requirement: Profile compatibility
`--hardened` SHALL set read-only config, default resource limits, and no SSH/GitHub mounts. When a proxy mode is active, it SHALL use isolated gateway mode where Docker supports it; in `direct` mode it does not enable a proxy stack. `--hardened` MUST reject `--ssh` and `--github`. `--isolated` SHALL NOT be accepted as a flag.

#### Scenario: Deprecated alias
- **WHEN** the user passes `--isolated`
- **THEN** `init` rejects the unknown argument and exits non-zero

#### Scenario: Hardened denylist
- **WHEN** the user passes `--hardened --egress denylist`
- **THEN** the stack uses the proxy with denylist policy and hardened settings

#### Scenario: Credential conflict
- **WHEN** the user passes `--hardened` with `--ssh` or `--github`
- **THEN** `init` exits non-zero
