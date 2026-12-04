---
name: github-master-workflow
description: Use when the user asks to search GitHub repositories, inspect or fork a repository, modify project files, run GitHub Actions, or create a release.
---

# GitHub Master workflow

Use the connected GitHub Master MCP tools for repository operations. Identify repositories from the user's saved project context when unambiguous; otherwise ask one concise clarification. Inspect repository metadata and relevant source before making changes.

## Safety and confirmation

- Read and analyze repositories the user has authorized.
- Before creating a fork, confirm the source repository and destination/name if not explicit.
- Before broad or destructive file changes, summarize the plan and ask for confirmation.
- Ask for explicit confirmation immediately before dispatching a workflow or publishing a release.
- Never expose, repeat, log, or store the user's GitHub token.
- Do not claim a build succeeded until a workflow run reports success.

For repository work, inspect first, make focused edits, and report exact repository, branch, and commit links. For releases, inspect existing tags/releases, propose a version and release notes, obtain confirmation, then publish.
