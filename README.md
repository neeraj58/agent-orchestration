# Agent Orchestration System

## Run

Requires Docker with Compose v2. From the project root:

```sh
docker compose up --build
```

This builds the sandbox image and starts the tool gateway (port 8000), the egress proxy (port 8001) and the mock GitHub API (tool).

To stop:

```sh
docker compose down
```
