import docker
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Tool Gateway")
docker_client = docker.from_env()

"""
This file represents the Tool Gateway. Temporal Activity Worker fleets will contact this 
server for tool calls like cli calls, code/command execution, external HTTP calls
"""

# Explicit per-agent tool grants: tenant -> agent -> tool 
# This comes from the AgentToolGrant table in our design, for simplicity, mocked here
AGENT_GRANTS = {
    ("tenant_1", "agent_dev_productivity", "github_cli"): {
        "allowed_hosts": ["github_api_server"], # host with which outbound connection will be made
        "credential_name": "tenant_1:github", #credential name in our key vault
    }
}


class ExecuteRequest(BaseModel):
    tenant_id: str
    user_id: str
    agent_id: str
    tool_name: str
    command: str


def run_in_sandbox(command: str) -> tuple[int, str]:
    container = docker_client.containers.create(
        image="agent-sandbox:latest",
        command=["/bin/sh", "-c", command],
        read_only=True,
        cap_drop=["ALL"],
        tmpfs={"/workspace": "size=64m"},
        network_mode="none",
        mem_limit="256m",
    )
    try:
        container.start()
        result = container.wait(timeout=10)
        exit_code = result.get("StatusCode", -1)
        output = container.logs(stdout=True, stderr=True).decode("utf-8", errors="replace")
        return exit_code, output
    finally:
        container.remove(force=True)


@app.post("/v1/tools/execute")
def execute_tool(req: ExecuteRequest):
    grant = AGENT_GRANTS.get((req.tenant_id, req.agent_id, req.tool_name))
    if not grant:
        raise HTTPException(status_code=403, detail="Tool not granted to agent")

    exit_code, output = run_in_sandbox(req.command)
    status = "ALLOWED" if exit_code == 0 else "FAILED"
    return {"status": status, "exit_code": exit_code, "output": output}