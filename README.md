# GitHub Master

GitHub Master is a private, self-hosted MCP server that lets ChatGPT work with GitHub through a dedicated set of tools.

## Included tools

- Identify the connected GitHub account
- Search repositories and inspect repository metadata
- Fork a repository
- Create branches
- Create or update UTF-8 text files
- Create and list GitHub Releases
- Dispatch GitHub Actions workflows and inspect recent runs

## Current limitations

This is an early MVP, not a finished hosted ChatGPT plugin.

- GitHub authentication currently uses a fine-grained personal access token supplied through the MCP connection's secure authentication UI. OAuth sign-in is not implemented.
- Release asset upload (for example APK files), workflow log retrieval, artifact download, and automatic build repair are not implemented yet.
- A public HTTPS MCP endpoint must be deployed before ChatGPT can connect. Do not use the placeholder URL in `mcp.json.template`.
- Never paste a GitHub token into chat, source files, commits, or issue comments.

## Deploy with Docker

The repository includes a Dockerfile. Deploy it as a web service on a host that supports Docker and HTTPS, then configure the service to listen on the platform-provided port if required by that host.

The MCP endpoint is `/mcp`; the health endpoint is `/health`.

## Local run

Requires Python 3.12 or newer.

```bash
python -m venv .venv
# Activate the virtual environment
pip install -r requirements.txt
uvicorn server.main:app --host 127.0.0.1 --port 8000
```

Check `http://127.0.0.1:8000/health` for a JSON health response.

## GitHub token permissions

Use a fine-grained token and grant access only to repositories you intend to manage. Typical permissions:

- Metadata: read-only
- Contents: read and write
- Actions: read and write
- Administration: only if a specific operation requires it

The token's account must also be allowed to create forks. GitHub may require additional permissions for particular repositories or organization policies.

## ChatGPT connection

After deployment, replace the placeholder host in `mcp.json.template` with the real HTTPS MCP endpoint and complete the supported private-plugin connection flow. The template is not a working endpoint until that deployment and authentication setup are complete.

Before dispatching workflows or publishing releases, the assistant must obtain explicit confirmation.

## Development checks

```bash
python -m compileall -q server
```
