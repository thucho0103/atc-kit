# atc — agent-tool-cli

Quickstart. For the full operator manual (every command, output
contract, error model, recipes), see [USAGE.md](USAGE.md). For the
LLM-optimized lookup reference, see [AGENT.md](AGENT.md).

Minimal CLI exposing GitHub, GitLab, and Jira operations for AI agents.

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Auth (.env or env vars)

Copy the template and fill in real values. Real env vars always win over `.env`:

```bash
cp .env.example .env
```

`atc` auto-loads `.env` from the current directory (or one level above the
package) on startup via `python-dotenv`. To skip auto-load, set
`ATC_NO_DOTENV=1` in your shell. Variables also can be exported directly.

| Variable | Required by | Notes |
|---|---|---|
| `GITHUB_TOKEN` | `github` | Personal access token |
| `GITLAB_TOKEN` | `gitlab` | Personal access token |
| `GITLAB_URL` | `gitlab` | Defaults to `https://gitlab.com` |
| `JIRA_SERVER_URL` | `jira` | e.g. `https://x.atlassian.net` |
| `JIRA_USER_EMAIL` | `jira` | Account email |
| `JIRA_API_TOKEN` | `jira` | API token (Atlassian account → Security → API tokens). Ignored if `JIRA_PERSONAL_ACCESS_TOKEN` is set. |
| `JIRA_PERSONAL_ACCESS_TOKEN` | `jira` | Personal Access Token (Atlassian → Security → API tokens → "Create token"). When set, takes precedence over `JIRA_USER_EMAIL` + `JIRA_API_TOKEN`. |
| `JIRA_API_VERSION` | `jira` | `2` (default, Cloud) \| `3` \| `latest` (DC). Accepts `v2` etc. |

### Jira API version

`atc` defaults to Jira REST API **v2** (the Cloud canonical version) and
passes it explicitly to the `jira` client. Switch via `JIRA_API_VERSION`:

```bash
# in .env or shell
JIRA_API_VERSION=3       # or "v3", "latest"
```

## Run

```bash
python -m atc --help
python -m atc github list-prs --repo owner/name --status open
python -m atc jira get-issue --ticket-id PROJ-123
```

## Build a single-binary executable

```bash
pip install pyinstaller
python build.py --clean           # produces dist/atc  (or dist/atc.exe on Windows)
```

Output:

- **macOS**   → `dist/atc`  (Mach-O arm64/x64)
- **Linux**   → `dist/atc`
- **Windows** → `dist/atc.exe`

PyInstaller does not cross-compile — run `build.py` on the same OS you
want a binary for. Use `ATC_NO_DOTENV=1` to skip `.env` loading and
`ATC_QUIET=1` to suppress the first-run hint.

To use the binary:

```bash
./dist/atc --help
cp .env.example .env       # next to the binary, or rely on env vars
./dist/atc github list-prs --repo owner/name --status open
```

Build flags:

- `python build.py --clean` — wipe `build/` and `dist/` first
- `python build.py --onedir` — emit a folder instead of a onefile binary
  (currently warns that `atc.spec` is pinned to onefile; edit the spec
  to switch)
