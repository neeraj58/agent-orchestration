# Agent Orchestration System

Design: [DESIGN.pdf](DESIGN.pdf) · Requirements: [REQUIREMENTS.md](REQUIREMENTS.md)

This repository contains a proof of concept for the design's sandboxing and tool-call path: the Tool Gateway, hardened sandbox containers and the Egress Proxy.

## Run

Requires Docker with Compose v2. From the project root:

```sh
docker compose up --build
```

This builds the sandbox image and starts the Tool Gateway on port 8000. The Egress Proxy and the mock GitHub API are only reachable inside the Docker network.

To stop:

```sh
docker compose down
```

## Components

| File | Role |
|---|---|
| `sandbox/tool_gateway.py` | Checks the agent's tool grant, then routes API tools to the Egress Proxy and execution tools to a sandbox |
| `sandbox/egress_proxy.py` | Enforces the host allowlist and injects the tenant credential from a mock Key Vault |
| `sandbox/sandboxed_container/Dockerfile` | Sandbox image: non-root user, `/workspace` as working directory |
| `tools/github_api_server.py` | Mock GitHub API that only answers requests carrying the tenant's token |

## Try it

**API tool:** the gateway calls the mock GitHub API through the Egress Proxy, which checks the host and adds the token. The caller never sees the token.

```sh
curl -s localhost:8000/v1/tools/execute -H 'Content-Type: application/json' -d '{"tenant_id":"tenant_1","user_id":"user_1","agent_id":"agent_dev_productivity","tool_name":"github_api","api_call":{"method":"GET","url":"http://github-api/repos"}}'
```

**Execution tool:** the command runs in a throwaway sandbox with no network.

```sh
curl -s localhost:8000/v1/tools/execute -H 'Content-Type: application/json' -d '{"tenant_id":"tenant_1","user_id":"user_1","agent_id":"agent_dev_productivity","tool_name":"run_code","command":"id && python3 -c \"print(sum(range(10)))\""}'
```

**Cross-tenant:** `tenant_2` calling `tenant_1`'s agent and tool is rejected with 403.

```sh
curl -s localhost:8000/v1/tools/execute -H 'Content-Type: application/json' -d '{"tenant_id":"tenant_2","user_id":"user_1","agent_id":"agent_dev_productivity","tool_name":"github_api","api_call":{"method":"GET","url":"http://github-api/repos"}}'
```

**No secrets in the sandbox:** dump the sandbox's environment; the token isn't there.

```sh
curl -s localhost:8000/v1/tools/execute -H 'Content-Type: application/json' -d '{"tenant_id":"tenant_1","user_id":"user_1","agent_id":"agent_dev_productivity","tool_name":"run_code","command":"env"}'
```

A tool the agent isn't granted (e.g. `"tool_name":"aws_cli"`) returns 403. An API call to a host outside the allowlist (e.g. `http://evil.example.com/`) is blocked by the proxy with 403.

## What this PoC covers

| Design claim | How it's shown |
|---|---|
| Explicit grant check (tenant → agent → tool) | Ungranted tools and cross-tenant calls return 403 |
| API tools go through the Egress Proxy | Host allowlist enforced; credential injected outside the sandbox |
| Zero secrets in the sandbox or agent output | Token never appears in sandbox `env` or in responses |
| Locked-down sandbox | Read-only root, in-memory `/workspace`, all capabilities dropped, non-root, no privilege escalation |
| Resource limits | CPU, memory, pids and a 10-second timeout (returns `TIMEOUT`) |
| One sandbox per call | Container is destroyed after every call |

## Not covered (deliberately)

| Design | This PoC |
|---|---|
| gVisor (`runsc`) | Docker's default `runc`; switching is a runtime setting, not a code change |
| Warm pool of pre-started pods | Fresh container per call |
| Execution tools reach the network through the Egress Proxy (e.g. `gh`, `git`) | Sandbox has no network at all |
| Postgres with Row-Level Security for grants | In memory |
| Audit log of every tool call in Postgres | Not implemented |
| Allowlists for methods and paths | Hosts only |
| Kubernetes NetworkPolicy and RuntimeClass | Docker networks in Compose |
| Tool Gateway creates sandbox pods through the Kubernetes API | Tool Gateway uses the Docker socket (root-equivalent on the host; local only) |
| Tool Gateway is called only by the internal Activity Worker, with the tenant taken from the verified JWT | Tool Gateway trusts `tenant_id` and `agent_id` from the request body; anyone who can reach port 8000 can claim any tenant |

Routing any outbound traffic from sandbox skipped due to lack of time for implementing a signed token with claims which could be validated by the egress proxy. On production, the Tool Gateway will give the sandbox a signed token with a ttl and claims which can be validated by egress proxy.
