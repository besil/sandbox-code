# Spec Delta

## ADDED Requirements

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
