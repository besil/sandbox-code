# Spec Delta

## MODIFIED Requirements

### Requirement: Profile compatibility
`--hardened` SHALL set read-only config, resource limits, no SSH/GitHub mounts, and isolated gateway mode. `--hardened` MUST reject `--ssh` and `--github`. `--isolated` SHALL NOT be accepted as a flag.

#### Scenario: Deprecated alias
- **WHEN** the user passes `--isolated`
- **THEN** `init` rejects the unknown argument and exits non-zero

#### Scenario: Hardened denylist
- **WHEN** the user passes `--hardened --egress denylist`
- **THEN** the stack uses the proxy with denylist policy and hardened settings

#### Scenario: Credential conflict
- **WHEN** the user passes `--hardened` with `--ssh` or `--github`
- **THEN** `init` exits non-zero
