# network-isolation Specification

## Purpose

Defines how the sandbox is exposed to clients and how outbound traffic is restricted in default and isolated modes.

## Requirements

### Requirement: Default network exposure
Without a proxy mode (`--egress direct`), the sandbox SHALL use the default bridge network and publish the OpenCode port on `${SANDBOX_BIND}:${SANDBOX_PORT}`. The default bind address SHALL be `0.0.0.0`, and `init`/`run` MUST warn that the server is reachable on the LAN over HTTP.

#### Scenario: LAN publication
- **WHEN** the project runs with the default settings
- **THEN** the OpenCode port is reachable on the host's LAN addresses

#### Scenario: Exposure warning
- **WHEN** the bind address is `0.0.0.0`
- **THEN** the CLI prints a warning about plain HTTP and LAN exposure

#### Scenario: Proxy mode exposure
- **WHEN** the project uses `--egress allowlist`, `--egress denylist`, or `--egress internet-only`
- **THEN** the bridge publication is replaced by the proxy stack and port-forwarder

#### Scenario: TUI-only exposure
- **WHEN** the project uses `--no-publish`
- **THEN** no host port is published and no port-forwarder is generated

### Requirement: Isolated stack
With `--egress allowlist`, `--egress denylist`, or `--egress internet-only`, the generated stack SHALL contain an internal-only `opencode` service and a dual-homed egress proxy. Unless `--no-publish` is used, it SHALL also contain a dual-homed TCP port-forwarder. The `opencode` service MUST NOT publish ports; the forwarder SHALL publish the host port.

#### Scenario: Services generated
- **WHEN** the user initializes with a proxy egress mode
- **THEN** the Compose file contains `egress-proxy` and no published port on `opencode`; `port-forward` is present unless `--no-publish` was used

#### Scenario: Inbound path
- **WHEN** a client connects to the published host port
- **THEN** the forwarder relays the connection to `opencode:4096`

#### Scenario: TUI-only
- **WHEN** the project uses `--no-publish`
- **THEN** no host port is published and the TUI connects over container loopback

### Requirement: Internal network
The proxy stack SHALL attach `opencode` only to a network with `internal: true`. Where supported, the network MUST use `gateway_mode_ipv4: isolated` so the container cannot reach host services through the bridge gateway.

#### Scenario: No direct egress
- **WHEN** a process inside `opencode` connects directly to an external address
- **THEN** the connection fails because the internal network has no default route

#### Scenario: Gateway isolation
- **WHEN** the Docker daemon supports isolated gateway mode
- **THEN** the generated network uses it and no bridge address is exposed

#### Scenario: Unsupported gateway mode
- **WHEN** the Docker daemon does not support isolated gateway mode
- **THEN** `init` falls back to `internal: true` and warns about the reachable bridge gateway

### Requirement: Egress proxy allowlist
The egress proxy SHALL be the only path from `opencode` to external networks. In allowlist mode it SHALL allow only listed domains; in denylist mode it SHALL deny listed domains and allow the rest.

#### Scenario: Allowed domain
- **WHEN** the agent requests an allowlisted domain in allowlist mode
- **THEN** the proxy establishes the tunnel and logs it

#### Scenario: Denied domain
- **WHEN** the agent requests a domain not in the allowlist in allowlist mode
- **THEN** the proxy refuses the request and logs the denial

#### Scenario: Denylisted domain
- **WHEN** the agent requests a domain in the denylist in denylist mode
- **THEN** the proxy refuses the request and logs the denial

#### Scenario: Unlisted domain in denylist mode
- **WHEN** the agent requests a domain not in the denylist in denylist mode
- **THEN** the proxy forwards the request

### Requirement: Empty allowlist default
Allowlist mode SHALL generate an empty allowlist by default and MUST warn that all egress is blocked until domains are added. Denylist mode SHALL generate an empty denylist by default and MUST warn that all egress is allowed. `init --allow` or `--deny` SHALL update only the active list.

#### Scenario: No domains
- **WHEN** an allowlist project starts with no domains
- **THEN** all egress is denied and the CLI warns before and at run time

#### Scenario: Empty denylist
- **WHEN** a denylist project starts with no domains
- **THEN** all egress is allowed and the CLI warns before and at run time

#### Scenario: Add a domain
- **WHEN** the user runs `init --allow api.example.com` in allowlist mode
- **THEN** the allowlist contains the domain and the Compose stack is otherwise unchanged

### Requirement: Allowlist file protection
The active egress list and generated Squid configuration SHALL live in `.sandbox-code/`. The `opencode` service SHALL mount `.sandbox-code` read-only at `/workspace/.sandbox-code`, so the agent can read them but MUST NOT modify them. The host-side `init --allow`/`--deny` workflow remains authoritative.

#### Scenario: Agent can read the allowlist
- **WHEN** a process inside `opencode` reads the active list file
- **THEN** the read succeeds

#### Scenario: Agent cannot edit the allowlist
- **WHEN** a process inside `opencode` attempts to write to the active list file
- **THEN** the write fails with a read-only filesystem error

#### Scenario: Host updates the allowlist
- **WHEN** the user runs `sandbox-code init --allow` or `--deny` on the host
- **THEN** the active list and `.sandbox-code/squid.conf` are updated and the proxy can be restarted

### Requirement: Package and init egress
The proxy-mode entrypoint SHALL configure the package manager to use the egress proxy before running the init script. In allowlist mode installs MUST fail when a required domain is missing; in denylist mode installs fail only when a required domain is blocked.

#### Scenario: Init install through proxy
- **WHEN** the init script installs from an allowlisted registry
- **THEN** the install succeeds through the proxy

#### Scenario: Missing package domain
- **WHEN** the init script needs a registry not in the allowlist
- **THEN** the install fails and the logs show the denied request

#### Scenario: Denylist blocked domain
- **WHEN** the init script needs a registry present in the denylist
- **THEN** the install fails and the logs show the denied request

### Requirement: Credential mounts excluded
The hardened profile MUST NOT mount SSH keys or GitHub credentials. `init` SHALL reject `--hardened` combined with `--ssh` or `--github`.

#### Scenario: Conflicting flags
- **WHEN** the user passes `--hardened --github`
- **THEN** `init` exits non-zero and writes no files

### Requirement: DNS limitation documented
The system SHALL document that proxy modes block traffic but do not prevent DNS resolution, and that a DNS-filtering sidecar is not part of the default profile.

#### Scenario: Documentation warning
- **WHEN** the user reads the egress documentation
- **THEN** the DNS limitation and the optional hardening path are described

### Requirement: Host firewall scope
The sandbox SHALL NOT claim host-level network isolation. The legacy nft/iptables firewall SHALL be removed from the runtime path; network restriction MUST rely on the proxy modes or direct networking.

#### Scenario: No host firewall dependency
- **WHEN** the project runs on a host without nft or iptables
- **THEN** direct and proxy modes still start, subject to the documented network model

### Requirement: In-container client path
The in-container TUI client SHALL connect to the server over loopback and MUST NOT require the published host port. In proxy modes it SHALL run in the internal-only `opencode` container and use the configured egress proxy; the port-forwarder remains the inbound path for external clients.

#### Scenario: Direct mode loopback
- **WHEN** the project uses direct egress and the TUI attaches
- **THEN** the TUI connects to the server over `127.0.0.1` without depending on the published host port

#### Scenario: Proxy mode loopback
- **WHEN** the project uses allowlist or denylist egress and the TUI attaches
- **THEN** the TUI connects to the server over loopback inside the internal-only `opencode` container

#### Scenario: Proxy egress
- **WHEN** the in-container TUI requests a model in a proxy mode
- **THEN** the request uses the configured egress proxy

#### Scenario: External clients unchanged
- **WHEN** an external client connects to the published host port
- **THEN** the existing publication or port-forwarder path is unchanged
