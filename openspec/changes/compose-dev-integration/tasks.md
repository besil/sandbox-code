# Tasks

## 1. Init and CLI integration

- [x] 1.1 Add `--fragment`, `--standalone`, and host Compose auto-detection to `init`; detect only a root `docker-compose.yml`, `docker-compose.yaml`, `compose.yaml`, or `compose.yml` (ignore override files and subdirectories) and verify fragment mode is used when one exists and `--standalone` is not supplied.
- [x] 1.2 Reject fragment mode with a proxy egress mode (whether `--fragment` or auto-detected) before writing files; verify the command exits non-zero and leaves `.sandbox-code` unchanged.
- [x] 1.3 Refuse a standalone <-> fragment mode change while the sandbox container exists, and warn from `run`/`status` when a standalone project gains a root host Compose file; verify the error tells the user to run `sandbox-code stop --down`.

## 2. Compose rendering

- [x] 2.1 Extend `ComposeConfig` and `render_compose` for fragment mode: omit the top-level `name`, keep a unique `container_name`, and attach `opencode` to the host project's `default` network; verify `docker compose config -q` on a fragment included by a sample host compose.
- [x] 2.2 Verify the fragment contains no `/var/run/docker.sock` mount, no control service, and no `SANDBOX_CONTROL_*` variables.
- [ ] 2.3 Verify project environment settings passed by the host Compose `env_file`/`environment` are present inside `opencode`.

## 3. Host Compose integration

- [ ] 3.1 Add a sample host Compose file with Postgres, RabbitMQ, a generic web service, and the sandbox include; verify `docker compose up -d` starts all services.
- [ ] 3.2 Verify the agent can reach `postgres`, `rabbitmq`, and the web API by service name; run `psql`, a RabbitMQ management API call, and an HTTP health request from `opencode`.
- [ ] 3.3 Verify the agent can modify a source file and that the host web service sees the change; verify `.sandbox-code` remains read-only inside `opencode`.
- [x] 3.4 Verify a project without a host Compose file still works in standalone mode and that `init --fragment` in a blank project produces a fragment.
- [ ] 3.5 Verify `/var/run/docker.sock` is absent inside `opencode` and no restart/rebuild/logs API is reachable; confirm lifecycle actions are performed only from the host with `docker compose`.

## 4. Documentation

- [x] 4.1 Document the host `include` pattern, auto-detected fragment mode, the greenfield standalone -> add host Compose -> `init --force` migration, project network/env overrides, and generic Postgres/RabbitMQ/web examples in README.
- [ ] 4.2 Document that the agent has no service-control API and no Docker socket, and that restart/recreate/rebuild/logs are host-side `docker compose` actions; verify every example command.
- [x] 4.3 Update AGENTS.md with the fragment architecture, the no-socket/no-control boundary, and the absence of a `dev` command.

## Workflow follow-up

- Get explicit approval before implementing these tasks.
- After implementation and verification, archive the change.
