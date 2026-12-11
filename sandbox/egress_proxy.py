import base64
import os
import httpx
from fastapi import FastAPI, HTTPException, Request, Response

app = FastAPI(title="Egress Proxy")

"""
Intercepts outbound HTTP traffic from sandbox containers.
Enforces per-grant allowed_hosts and injects credentials from the key vault
so secrets never enter the sandbox container.
"""

# Mock Key Vault: credential_name -> secret
KEY_VAULT = {
    "tenant_1:github": "ghp_secret_tenant_1_token",
}

# Maps allowed hostnames to actual upstream URLs
UPSTREAM_MAP = {
    "github_api_server": os.environ.get("GITHUB_API_UPSTREAM", "http://127.0.0.1:8002"),
}

# intercept http calls, add authentication and forward to target
@app.api_route("/{path:path}", methods=["GET", "POST"])
async def proxy(request: Request):
    proxy_auth = request.headers.get("proxy-authorization", "")
    if not proxy_auth.startswith("Basic "):
        raise HTTPException(status_code=403, detail="Missing proxy credentials")

    decoded = base64.b64decode(proxy_auth.split(" ", 1)[1]).decode()
    allowed_hosts_str, cred_name = decoded.split(":", 1)

    target_host = request.headers.get("host", "").split(":")[0]
    if target_host not in allowed_hosts_str.split(","):
        raise HTTPException(status_code=403, detail=f"Host '{target_host}' blocked")

    upstream = UPSTREAM_MAP.get(target_host)
    if not upstream:
        raise HTTPException(status_code=502, detail=f"Unknown host '{target_host}'")

    secret = KEY_VAULT.get(cred_name)
    headers = {"Authorization": f"Bearer {secret}"} if secret else {}

    async with httpx.AsyncClient() as client:
        resp = await client.request(
            request.method,
            f"{upstream}{request.url.path}",
            headers=headers,
            content=await request.body(),
        )
    return Response(content=resp.content, status_code=resp.status_code)
