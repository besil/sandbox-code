# Tasks

## 1. Init and CLI integration

- [ ] 1.1 Add `--fragment`, `--standalone`, `--no-control`, and host Compose auto-detection to `init`; verify fragment mode is used when a host `docker-compose.yml` exists and `--standalone` is not supplied.
- [ ] 1.2 Reject `--fragment` with a proxy egress mode before writing files; verify the command exits non-zero and leaves `.sandbox-code` unchanged.
- [ ] 1.3 Generate and persist `SANDBOX_CONTROL_TOKEN` in `.sandbox-code/.env` with mode 0600; verify the value is stable across `init --force` and absent with `--no-control`.

## 2. Compose rendering

- [ ] 2.1 Extend `ComposeConfig` and `render_compose` for fragment mode: omit the top-level `name`, keep a unique `container_name`, and add `--fragment` output; verify `docker compose config -q` on a fragment included by a sample host compose.
- [ ] 2.2 Add the internal `sandbox-control` network and attach `opencode` to the host project default network plus the control network; verify `docker compose config` shows both networks.
- [ ] 2.3 Define `sandbox-control` in the fragment with the Docker socket, the project root mounted read-only, the control token, no published ports, and only the internal network; verify `docker compose config` and `docker compose ps`.
- [ ] 2.4 Pass `SANDBOX_CONTROL_URL` and `SANDBOX_CONTROL_TOKEN` to `opencode` when control is enabled; verify the variables appear in the container environment and are absent with `--no-control`.

## 3. Control service

- [ ] 3.1 Add `control/` with a Dockerfile providing Docker CLI + Compose plugin and a Python standard-library HTTP server; verify the image builds and starts.
- [ ] 3.2 Implement `GET /health`, `GET /services`, and bounded `GET /logs/{service}?tail=N`; verify authentication, service validation, and the tail cap.
- [ ] 3.3 Implement `POST /restart/{service}`, `POST /recreate/{service}`, and `POST /rebuild/{service}` with fixed argument arrays; verify `restart`, `recreate`, and `rebuild` against a sample service.
- [ ] 3.4 Reject unknown services, `opencode`, `sandbox-control`, destructive operations, `exec`, and rebuild requests for services without a `build` section; verify each rejection returns a client error and performs no action.
- [ ] 3.5 Add unit tests for token validation, service allowlisting, command construction, log bounds, and destructive-action rejection; verify `python3 -m unittest discover tests` passes.

## 4. Host Compose integration

- [ ] 4.1 Add a sample host Compose file with Postgres, RabbitMQ, a generic web service, and the sandbox include; verify `docker compose up -d` starts all services.
- [ ] 4.2 Verify the agent can reach `postgres`, `rabbitmq`, and the web API by service name; run `psql`, a RabbitMQ management API call, and an HTTP health request from `opencode`.
- [ ] 4.3 Verify the agent can restart and recreate the web service through the control API and observe the change via logs and the API.
- [ ] 4.4 Verify the agent can modify a source file and that the host web service sees the change; verify `.sandbox-code` remains read-only inside `opencode`.
- [ ] 4.5 Verify a project without a host Compose file still works in standalone mode and that `init --fragment` without a host Compose requires `--no-control` or fails clearly.

## 5. Documentation

- [ ] 5.1 Document the host `include` pattern, fragment mode, project network/env overrides, and generic Postgres/RabbitMQ/web examples in README.
- [ ] 5.2 Document the control API, token, allowed actions, guardrails, and the fact that the host lifecycle uses plain `docker compose`; verify every example command.
- [ ] 5.3 Update AGENTS.md with the fragment/control architecture, security boundary, and the absence of a `dev` command.

## Workflow follow-up

- Get explicit approval before implementing these tasks.
- After implementation and verification, archive the change.
