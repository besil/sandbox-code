# Spec Delta

## MODIFIED Requirements

### Requirement: Run lifecycle
`sandbox-code run` SHALL start the Compose stack detached and wait for the OpenCode health check. On success it SHALL print the connection details, then follow Compose logs until interrupted. With `-d`/`--detach` it SHALL return after printing the details. Interrupting the log stream MUST stop the Compose services and exit 0. `--timeout` MUST bound the health wait in both modes. `--foreground`, `-f`, and `--no-wait` MUST be rejected as unknown arguments.

#### Scenario: Successful start
- **WHEN** the stack starts and `/api/info` becomes healthy without `-d`
- **THEN** `run` prints the connection details and follows the Compose logs until interrupted

#### Scenario: Health failure
- **WHEN** the stack does not become healthy within the configured timeout
- **THEN** `run` prints recent logs and a remediation hint, and exits non-zero

#### Scenario: Foreground mode
- **WHEN** the user passes `--foreground` or `-f`
- **THEN** `run` rejects the command as an unknown argument and exits non-zero before starting the stack

#### Scenario: No-wait mode
- **WHEN** the user passes `--no-wait`
- **THEN** `run` rejects the command as an unknown argument and exits non-zero before starting the stack

#### Scenario: Detached start
- **WHEN** the user passes `-d` or `--detach`
- **THEN** `run` prints the connection details and returns without following logs, leaving the stack running

#### Scenario: Interrupt stops the stack
- **WHEN** the user presses Ctrl-C while `run` is attached
- **THEN** the CLI stops the Compose services and exits 0

#### Scenario: Detached health failure
- **WHEN** the stack does not become healthy within the configured timeout and `-d` was passed
- **THEN** `run` prints the same diagnostic and exits non-zero without following logs
