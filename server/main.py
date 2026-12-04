from __future__ import annotations

import base64
import os
from typing import Any
from urllib.parse import quote

import httpx
from mcp.server.fastmcp import Context, FastMCP
from starlette.responses import JSONResponse
from starlette.routing import Route

GITHUB_API = "https://api.github.com"
GITHUB_API_VERSION = "2022-11-28"
mcp = FastMCP("GitHub Master", stateless_http=True)


def _token(ctx: Context) -> str:
    """Read the per-request GitHub token from the Authorization header."""
    request = ctx.request_context.request
    headers = getattr(request, "headers", {}) or {}
    value = headers.get("authorization", "")
    if value.lower().startswith("bearer "):
        value = value[7:].strip()
    if not value:
        raise ValueError(
            "Missing GitHub token. Connect GitHub Master using its secure "
            "connection settings; never paste the token into chat."
        )
    return value


async def gh(
    ctx: Context,
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    body: dict[str, Any] | None = None,
) -> Any:
    token = _token(ctx)
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": GITHUB_API_VERSION,
    }
    async with httpx.AsyncClient(timeout=45) as client:
        response = await client.request(
            method,
            f"{GITHUB_API}{path}",
            headers=headers,
            params=params,
            json=body,
        )
    if response.status_code >= 400:
        try:
            detail = response.json()
        except ValueError:
            detail = response.text[:1000]
        raise RuntimeError(f"GitHub API {response.status_code}: {detail}")
    if response.status_code == 204:
        return {"success": True}
    return response.json()


@mcp.tool()
async def github_me(ctx: Context) -> dict[str, Any]:
    """Show the GitHub account associated with the connected token."""
    user = await gh(ctx, "GET", "/user")
    return {
        "login": user.get("login"),
        "name": user.get("name"),
        "html_url": user.get("html_url"),
    }


@mcp.tool()
async def search_repositories(
    ctx: Context, query: str, per_page: int = 10
) -> dict[str, Any]:
    """Search public GitHub repositories using GitHub search syntax."""
    data = await gh(
        ctx,
        "GET",
        "/search/repositories",
        params={
            "q": query,
            "per_page": max(1, min(per_page, 30)),
            "sort": "stars",
            "order": "desc",
        },
    )
    return {
        "total_count": data.get("total_count", 0),
        "items": [
            {
                "full_name": item["full_name"],
                "description": item.get("description"),
                "html_url": item["html_url"],
                "default_branch": item.get("default_branch"),
                "language": item.get("language"),
                "stargazers_count": item.get("stargazers_count"),
            }
            for item in data.get("items", [])
        ],
    }


@mcp.tool()
async def get_repository(ctx: Context, owner: str, repo: str) -> dict[str, Any]:
    """Get repository metadata and the connected user's permissions."""
    data = await gh(ctx, "GET", f"/repos/{quote(owner)}/{quote(repo)}")
    fields = [
        "full_name", "html_url", "description", "private", "default_branch",
        "fork", "permissions", "archived", "license", "language",
    ]
    return {key: data.get(key) for key in fields}


@mcp.tool()
async def fork_repository(
    ctx: Context,
    owner: str,
    repo: str,
    organization: str | None = None,
    name: str | None = None,
) -> dict[str, Any]:
    """Request a fork into the connected user's account or an authorized organization."""
    body: dict[str, Any] = {}
    if organization:
        body["organization"] = organization
    if name:
        body["name"] = name
    data = await gh(
        ctx, "POST", f"/repos/{quote(owner)}/{quote(repo)}/forks", body=body
    )
    return {
        "full_name": data.get("full_name"),
        "html_url": data.get("html_url"),
        "clone_url": data.get("clone_url"),
        "default_branch": data.get("default_branch"),
        "message": "Fork requested. GitHub may take a short time to finish.",
    }


@mcp.tool()
async def create_release(
    ctx: Context,
    owner: str,
    repo: str,
    tag_name: str,
    name: str,
    body: str,
    target_commitish: str = "",
    draft: bool = False,
    prerelease: bool = False,
) -> dict[str, Any]:
    """Create a GitHub Release. Publishing requires explicit user confirmation."""
    payload = {
        "tag_name": tag_name,
        "name": name,
        "body": body,
        "draft": draft,
        "prerelease": prerelease,
    }
    if target_commitish:
        payload["target_commitish"] = target_commitish
    data = await gh(
        ctx, "POST", f"/repos/{quote(owner)}/{quote(repo)}/releases", body=payload
    )
    return {
        "id": data.get("id"),
        "tag_name": data.get("tag_name"),
        "name": data.get("name"),
        "html_url": data.get("html_url"),
        "draft": data.get("draft"),
        "prerelease": data.get("prerelease"),
    }


@mcp.tool()
async def list_releases(
    ctx: Context, owner: str, repo: str, per_page: int = 10
) -> list[dict[str, Any]]:
    """List recent releases for a repository."""
    data = await gh(
        ctx,
        "GET",
        f"/repos/{quote(owner)}/{quote(repo)}/releases",
        params={"per_page": max(1, min(per_page, 30))},
    )
    return [
        {
            "tag_name": item.get("tag_name"),
            "name": item.get("name"),
            "html_url": item.get("html_url"),
            "published_at": item.get("published_at"),
            "draft": item.get("draft"),
            "prerelease": item.get("prerelease"),
        }
        for item in data
    ]


@mcp.tool()
async def create_branch(
    ctx: Context,
    owner: str,
    repo: str,
    branch_name: str,
    from_branch: str | None = None,
) -> dict[str, Any]:
    """Create a branch from the selected branch or repository default branch."""
    repo_data = await gh(ctx, "GET", f"/repos/{quote(owner)}/{quote(repo)}")
    base = from_branch or repo_data.get("default_branch") or "main"
    ref = await gh(
        ctx,
        "GET",
        f"/repos/{quote(owner)}/{quote(repo)}/git/ref/heads/{quote(base, safe='')}",
    )
    result = await gh(
        ctx,
        "POST",
        f"/repos/{quote(owner)}/{quote(repo)}/git/refs",
        body={"ref": f"refs/heads/{branch_name}", "sha": ref["object"]["sha"]},
    )
    return {"ref": result.get("ref"), "sha": result.get("object", {}).get("sha")}


@mcp.tool()
async def dispatch_workflow(
    ctx: Context,
    owner: str,
    repo: str,
    workflow_id: str,
    ref: str,
    inputs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run a workflow_dispatch workflow. The workflow must support workflow_dispatch."""
    payload: dict[str, Any] = {"ref": ref}
    if inputs:
        payload["inputs"] = inputs
    await gh(
        ctx,
        "POST",
        f"/repos/{quote(owner)}/{quote(repo)}/actions/workflows/{quote(str(workflow_id))}/dispatches",
        body=payload,
    )
    return {"success": True, "message": "GitHub accepted the workflow dispatch."}


@mcp.tool()
async def list_workflow_runs(
    ctx: Context, owner: str, repo: str, per_page: int = 10
) -> dict[str, Any]:
    """List recent GitHub Actions workflow runs and their statuses."""
    data = await gh(
        ctx,
        "GET",
        f"/repos/{quote(owner)}/{quote(repo)}/actions/runs",
        params={"per_page": max(1, min(per_page, 30))},
    )
    return {
        "workflow_runs": [
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "status": item.get("status"),
                "conclusion": item.get("conclusion"),
                "html_url": item.get("html_url"),
                "created_at": item.get("created_at"),
                "head_branch": item.get("head_branch"),
            }
            for item in data.get("workflow_runs", [])
        ]
    }


@mcp.tool()
async def create_or_update_file(
    ctx: Context,
    owner: str,
    repo: str,
    path: str,
    content: str,
    message: str,
    branch: str | None = None,
) -> dict[str, Any]:
    """Create or update one UTF-8 text file, preserving its current blob SHA."""
    encoded_path = "/".join(quote(part, safe="") for part in path.split("/"))
    current = None
    try:
        current = await gh(
            ctx,
            "GET",
            f"/repos/{quote(owner)}/{quote(repo)}/contents/{encoded_path}",
            params={"ref": branch} if branch else None,
        )
    except RuntimeError as exc:
        if "GitHub API 404" not in str(exc):
            raise

    payload: dict[str, Any] = {
        "message": message,
        "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
    }
    if branch:
        payload["branch"] = branch
    if current and current.get("sha"):
        payload["sha"] = current["sha"]
    result = await gh(
        ctx,
        "PUT",
        f"/repos/{quote(owner)}/{quote(repo)}/contents/{encoded_path}",
        body=payload,
    )
    return {
        "path": result.get("content", {}).get("path"),
        "commit_sha": result.get("commit", {}).get("sha"),
        "html_url": result.get("content", {}).get("html_url"),
    }


async def health(_request):
    return JSONResponse({"status": "ok", "service": "github-master"})


app = mcp.streamable_http_app()
app.routes.append(Route("/health", health, methods=["GET"]))
