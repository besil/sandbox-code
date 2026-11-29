# network-isolation Specification

## Purpose

Defines how the sandbox is exposed to clients and how outbound traffic is restricted in default and isolated modes.

## Requirements

### Requirement: Default network exposure
Without `--isolated`, the sandbox SHALL use the default bridge network and publish the OpenCode port on `${SANDBOX_BIND}:${SANDBOX_PORT}`. The default bind address SHALL be `0.0.0.0`, and `init`/`run` MUST warn that the server is reachable on the LAN over HTTP.

#### Scenario: LAN publication
- **WHEN** the project runs with the default settings
- **THEN** the OpenCode port is reachable on the host's LAN addresses

#### Scenario: Exposure warning
- **WHEN** the bind address is `0.0.0.0`
- **THEN** the CLI prints a warning about plain HTTP and LAN exposure

### Requirement: Isolated stack
With `--isolated`, the generated stack SHALL contain an internal-only `opencode` service, a dual-homed egress proxy, and a dual-homed TCP port-forwarder. The `opencode` service MUST NOT publish ports; the forwarder SHALL publish the host port.

#### Scenario: Services generated
- **WHEN** the user initializes with `--isolated`
- **THEN** the Compose file contains the three services and no published port on `opencode`

#### Scenario: Inbound path
- **WHEN** a client connects to the published host port
- **THEN** the forwarder relays the connection to `opencode:4096`

### Requirement: Internal network
The isolated stack SHALL attach `opencode` only to a network with `internal: true`. Where supported, the network MUST use `gateway_mode_ipv4: isolated` so the container cannot reach host services through the bridge gateway.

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
The egress proxy SHALL be the only path from `opencode` to external networks. It SHALL allow HTTPS CONNECT only to domains in the allowlist and MUST deny all other requests.

#### Scenario: Allowed domain
- **WHEN** the agent requests an allowlisted domain over HTTPS
- **THEN** the proxy establishes the tunnel

#### Scenario: Denied domain
- **WHEN** the agent requests a domain not in the allowlist
- **THEN** the proxy refuses the request and logs the denial

### Requirement: Empty allowlist default
`--isolated` SHALL generate an empty allowlist by default. `init` and `run` MUST warn that the agent cannot reach a model until domains are added. `init --allow <domain>` SHALL add entries; on an existing project it MUST update only the allowlist.

#### Scenario: No domains
- **WHEN** an isolated project starts with an empty allowlist
- **THEN** model API calls fail and the CLI warns before and at run time

#### Scenario: Add a domain
- **WHEN** the user runs `init --allow api.example.com` on an isolated project
- **THEN** the proxy allowlist contains `api.example.com` and the Compose stack is otherwise unchanged

### Requirement: Allowlist file protection
The egress allowlist and generated Squid configuration SHALL live in `.sandbox-code/`. The `opencode` service SHALL mount `.sandbox-code` read-only at `/workspace/.sandbox-code`, so the agent can read them but MUST NOT modify them. The host-side `init --allow` workflow remains authoritative.

#### Scenario: Agent can read the allowlist
- **WHEN** a process inside `opencode` reads `/workspace/.sandbox-code/allowlist.txt`
- **THEN** the read succeeds

#### Scenario: Agent cannot edit the allowlist
- **WHEN** a process inside `opencode` attempts to write to `/workspace/.sandbox-code/allowlist.txt`
- **THEN** the write fails with a read-only filesystem error

#### Scenario: Host updates the allowlist
- **WHEN** the user runs `sandbox-code init --allow <domain>` on the host
- **THEN** `.sandbox-code/allowlist.txt` and `.sandbox-code/squid.conf` are updated and the proxy can be restarted to load them

### Requirement: Package and init egress
The isolated entrypoint SHALL configure the package manager to use the egress proxy before running the init script. Package installs MUST fail with a clear error when required package domains are not allowlisted.

#### Scenario: Init install through proxy
- **WHEN** the init script installs a package from an allowlisted registry
- **THEN** the install succeeds through the proxy

#### Scenario: Missing package domain
- **WHEN** the init script needs a registry not in the allowlist
- **THEN** the install fails and the logs show the denied request

### Requirement: Credential mounts excluded
The isolated profile MUST NOT mount SSH keys or GitHub credentials. `init` SHALL reject `--isolated` combined with `--ssh` or `--github`.

#### Scenario: Conflicting flags
- **WHEN** the user passes `--isolated --github`
- **THEN** `init` exits non-zero and writes no files

### Requirement: DNS limitation documented
The system SHALL document that the isolated network blocks traffic but does not prevent DNS resolution, and that a DNS-filtering sidecar is not part of the default profile.

#### Scenario: Documentation warning
- **WHEN** the user reads the isolation documentation
- **THEN** the DNS limitation and the optional hardening path are described

### Requirement: Host firewall scope
The sandbox SHALL NOT claim host-level network isolation. The legacy nft/iptables firewall SHALL be removed from the runtime path; isolation MUST rely on the internal network and egress proxy.

#### Scenario: No host firewall dependency
- **WHEN** the project runs on a host without nft or iptables
- **THEN** the default and isolated profiles still start, subject to the documented network model
