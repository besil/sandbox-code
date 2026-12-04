# Spec Delta

## MODIFIED Requirements

### Requirement: Credential mounts excluded
The hardened profile MUST NOT mount SSH keys or GitHub credentials. `init` SHALL reject `--hardened` combined with `--ssh` or `--github`.

#### Scenario: Conflicting flags
- **WHEN** the user passes `--hardened --github`
- **THEN** `init` exits non-zero and writes no files
