from fastapi import FastAPI, Header, HTTPException

app = FastAPI(title="Mock GitHub API")

VALID_TOKEN = "ghp_secret_tenant_1_token"


@app.get("/repos")
def list_repos(authorization: str | None = Header(default=None)):
    if authorization != f"Bearer {VALID_TOKEN}":
        raise HTTPException(status_code=401, detail="Missing or invalid token")
    return {"repos": ["agent-orchestration", "internal-infra"]}