"""
This file represents the Tool Gateway. Temporal Activity Worker fleets will contact this
server for tool calls like cli calls, code/command execution, external HTTP calls
"""

import os
from typing import Literal

import docker
import docker.errors
import httpx
import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Tool Gateway")
docker_client = docker.from_env()

EGRESS_PROXY_URL = os.environ.get("EGRESS_PROXY_URL", "http://127.0.0.1:8001")
SANDBOX_IMAGE = "agent-sandbox:latest"
EXECUTION_TIMEOUT_SEC = 10
API_TIMEOUT_SEC = 10

# Explicit per-agent tool grants: tenant -> agent -> tool
# This comes from the AgentToolGrant table in our design, for simplicity, mocked here
AGENT_GRANTS = {
    # API tool: the gateway makes the HTTP call through the Egress Proxy, no sandbox
    ("tenant_1", "agent_dev_productivity", "github_api"): {
        "tool_type": "api",
        "allowed_hosts": ["github-api"],  # hosts the Egress Proxy lets this tool reach
        "credential_name": "tenant_1:github",  # credential name in our key vault
    },
    # Execution tool: the command runs in a sandbox with no network access
    ("tenant_1", "agent_dev_productivity", "run_code"): {
        "tool_type": "execution",
    },
}


class ApiCall(BaseModel):
    method: Literal["GET", "POST"] = "GET"
    url: str
    body: str | None = None


class ExecuteRequest(BaseModel):
    tenant_id: str
    user_id: str
    agent_id: str
    tool_name: str
    command: str | None = None  # for execution tools
    api_call: ApiCall | None = None  # for API tools


def run_in_sandbox(command: str) -> tuple[str, int | None, str]:
    """Runs a command in a hardened, throwaway container with no network.

    Returns (status, exit_code, output).
    """
    container = docker_client.containers.create(
        image=SANDBOX_IMAGE,
        command=["/bin/sh", "-c", command],
        read_only=True,
        cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"],
        tmpfs={"/workspace": "size=64m,mode=1777"},
        working_dir="/workspace",
        network_mode="none",
        mem_limit="256m",
        nano_cpus=500_000_000,
        pids_limit=128,
    )
    try:
        container.start()
        try:
            result = container.wait(timeout=EXECUTION_TIMEOUT_SEC)
            status, exit_code = "COMPLETED", result.get("StatusCode", -1)
        except requests.exceptions.RequestException:
            status, exit_code = "TIMEOUT", None
            try:
                container.kill()
            except docker.errors.APIError:
                pass  # already exited
        output = container.logs(stdout=True, stderr=True).decode("utf-8", errors="replace")
        return status, exit_code, output
    finally:
        container.remove(force=True)


def call_via_egress_proxy(api_call: ApiCall, grant: dict) -> tuple[str, int | None, str]:
    """Sends an API tool's HTTP request through the Egress Proxy, which checks the
    host allowlist and injects the credential. Only the gateway can reach the proxy,
    so the claims passed in the proxy credentials can be trusted.

    Returns (status, http_status, response_body).
    """
    proxy = httpx.Proxy(
        EGRESS_PROXY_URL,
        auth=(",".join(grant["allowed_hosts"]), grant["credential_name"]),
    )
    try:
        with httpx.Client(proxy=proxy, timeout=API_TIMEOUT_SEC) as client:
            resp = client.request(api_call.method, api_call.url, content=api_call.body)
    except httpx.TimeoutException:
        return "TIMEOUT", None, ""
    except httpx.HTTPError as exc:
        return "ERROR", None, f"{type(exc).__name__}: {exc}"
    return "COMPLETED", resp.status_code, resp.text


@app.post("/v1/tools/execute")
def execute_tool(req: ExecuteRequest):
    grant = AGENT_GRANTS.get((req.tenant_id, req.agent_id, req.tool_name))
    if not grant:
        raise HTTPException(status_code=403, detail="Tool not granted to agent")

    tool_type = grant["tool_type"]

    if tool_type == "api":
        if req.api_call is None:
            raise HTTPException(status_code=400, detail="api_call is required for API tools")
        status, http_status, output = call_via_egress_proxy(req.api_call, grant)
        result = {"http_status": http_status}
    else:
        if req.command is None:
            raise HTTPException(status_code=400, detail="command is required for execution tools")
        try:
            status, exit_code, output = run_in_sandbox(req.command)
        except docker.errors.DockerException as exc:
            status, exit_code, output = "ERROR", None, f"{type(exc).__name__}: {exc}"
        result = {"exit_code": exit_code}

    return {"tool_type": tool_type, "status": status, **result, "output": output}
