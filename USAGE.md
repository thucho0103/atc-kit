# `atc` — usage guide

Operator manual. For the LLM-optimized lookup reference (compact,
command-by-command blocks), see [AGENT.md](AGENT.md).

`atc` is a CLI that gives an AI agent a thin, token-efficient bridge to
GitHub, GitLab, and Jira. It is designed to be called by an LLM-driven
agent: every command returns a small, structured payload (compact JSON
or plain text), and every error is a one-liner ending with `exit(1)`.
No stack traces, no UI prompts.

This guide is the operator manual. For quickstart instructions, see
[README.md](README.md).

---

## Contents

- [Install](#install)
- [Authentication](#authentication)
- [Output contract](#output-contract)
- [Error model](#error-model)
- [Commands](#commands)
  - [GitHub](#github)
  - [GitLab](#gitlab)
  - [Jira](#jira)
- [Recipes](#recipes)
- [Bundled executable](#bundled-executable)
- [Environment variables reference](#environment-variables-reference)

---

## Install

Dev install (recommended for iterating on the tool itself):

```bash
git clone <repo>
cd agent-cli
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m atc --help
```

Or just run the bundled binary (see [Bundled executable](#bundled-executable)).

## Authentication

`atc` reads auth from environment variables. Two layers are supported
and compose cleanly:

1. A `.env` file in the current working directory (or, in a bundled
   binary, next to the binary). See [`.env.example`](.env.example).
2. Real shell env vars. **Real env vars always win over `.env` values.**

Lookup order at startup (first hit wins):

1. The variable already set in the shell.
2. `<cwd>/.env`
3. `<exec-dir>/.env`  (frozen binary)
4. `<package-parent>/.env`  (dev mode, walking up from the package)

To skip `.env` loading entirely, set `ATC_NO_DOTENV=1`. To suppress the
first-run hint when no `.env` is found, set `ATC_QUIET=1`.

### Required variables per platform

| Platform | Variable | Notes |
|---|---|---|
| GitHub | `GITHUB_TOKEN` | Personal access token (`repo` scope for private repos) |
| GitLab | `GITLAB_TOKEN` | Personal access token |
| GitLab | `GITLAB_URL` | Defaults to `https://gitlab.com` |
| Jira | `JIRA_SERVER_URL` | e.g. `https://acme.atlassian.net` (no trailing slash) |
| Jira | `JIRA_USER_EMAIL` | Account email |
| Jira | `JIRA_API_TOKEN` | Atlassian API token (ignored if `JIRA_PERSONAL_ACCESS_TOKEN` is set) |
| Jira | `JIRA_PERSONAL_ACCESS_TOKEN` | Personal Access Token (newer Cloud option). When set, takes precedence over `JIRA_USER_EMAIL` + `JIRA_API_TOKEN`. Issued from id.atlassian.com → Security → API tokens → "Create token". |
| Jira | `JIRA_API_VERSION` | `2` (default, Cloud) \| `3` \| `latest` |

Setting up tokens:

```bash
cp .env.example .env
$EDITOR .env
# or, for a one-off run:
GITHUB_TOKEN=ghp_... python -m atc github list-prs --repo owner/name

### Jira auth: PAT vs. email + API token

Jira supports two authentication paths. Pick one — don't set both:

- **Personal Access Token (recommended).** Set `JIRA_PERSONAL_ACCESS_TOKEN`
  to the token created at id.atlassian.com → Security → API tokens →
  "Create token". Skip `JIRA_USER_EMAIL` and `JIRA_API_TOKEN`. PATs carry
  an explicit expiry (up to 365 days) and an audit trail.

- **Email + API token (legacy Basic Auth).** Set `JIRA_USER_EMAIL` and
  `JIRA_API_TOKEN` (the legacy API token from the same Security page).
  This is HTTP Basic Auth: `Authorization: Basic base64(email:token)`.

If `JIRA_PERSONAL_ACCESS_TOKEN` is non-empty, it wins and the email +
token pair is ignored. Both paths use the same REST endpoints; only the
auth header differs.

## Output contract

Two rules, in order of importance:

1. **No tracebacks.** Every command exits with status `0` on success and
   `1` on failure. On failure, the only thing on stderr is
   `Error: <reason>`. Nothing else.
2. **Compact JSON or plain text.** Successful responses are emitted on
   stdout. Lists and objects use compact JSON (no whitespace, no
   trailing newline besides the one from `print()`). The Jira
   description is converted from ADF to plain-text/markdown before
   being returned.

The same command may return a `dict` (one entity) or a `list[dict]`
(several entities) depending on the operation. `get-issue` returns a
single object; `list-prs` returns an array.

### What "trimmed" means

- Datetimes are ISO-8601 (e.g. `2025-11-04T12:34:56Z`).
- Empty strings, `null`, and `[]` are stripped from the response so the
  agent doesn't waste tokens on placeholder fields.
- Pull-request / merge-request metadata is projected to ~10 fields
  (number, title, state, source, target, author, url, dates, body).
- Issue metadata is projected to ~12 fields (key, summary, status,
  type, priority, project, assignee, reporter, labels, description,
  dates, url).

## Error model

Every error is funneled through one helper that prints
`Error: <reason>` to stderr and exits `1`. Examples:

```
Error: GITHUB_TOKEN is not set
Error: repo not found or not accessible: foo/bar
Error: PR #42 not found in foo/bar
Error: PR already exists for feat/x → main
Error: branch not found: feat/x
Error: issue not found: PROJ-123
Error: unknown status 'In Review' for PROJ-123; valid: ['To Do', 'In Progress', 'Done']
Error: create issue rejected on field 'customfield_10016': Option 'red' is not valid
Error: could not extract project key from: not a key
Error: mapping file not found: ./mapping.json
Error: mapping file is not valid JSON: Expecting value: line 1 column 1 (char 0)
Error: invalid JIRA_API_VERSION '99'; allowed: ['2', '3', 'latest']
Error: unexpected: <last-resort>
```

**For agents:** treat any `Error: …` line on stderr as a hard failure.
The exit code will be `1`. The body of the error is intended to be
self-explanatory and actionable — if it isn't, that's a bug.

---

## Commands

Top-level structure:

```
atc <platform> <action> [options]
```

`<platform>` is one of `github`, `gitlab`, `jira`. Each platform has
its own subcommands; see below. Run `atc <platform> --help` to see
them.

### GitHub

#### `atc github create-pr`

Create a pull request.

```
atc github create-pr \
  --repo   owner/name \
  --title  "Add login button" \
  --source feat/login-button \
  --target main \
  --body   "Implements the new login flow. Closes #123."
```

Required: `--repo`, `--title`, `--source`, `--target`.
Optional: `--body` (markdown).

Returns: a single PR object with fields `{number, title, state, draft,
merged, author, source, target, url, created_at, updated_at, body}`.

Common failure modes:

- `Error: PR already exists for feat/login-button → main` — open PR
  with that source/target already exists.
- `Error: branch not found: feat/x` — source or target branch missing.
- `Error: github API error: <message>` — anything else (auth, rate
  limit, etc.).

#### `atc github get-pr`

Fetch a single PR by number.

```
atc github get-pr --repo owner/name --id 42
```

Required: `--repo`, `--id` (PR number).

#### `atc github list-prs`

List PRs in a repository.

```
atc github list-prs --repo owner/name --status open
```

Required: `--repo`.
Optional: `--status` — `open` (default), `closed`, or `merged`. The
`merged` filter checks each PR's `merged` flag, so it does not return
"closed but not merged" PRs.

Returns: an array of PR objects (same shape as `get-pr`).

### GitLab

The GitLab subcommands mirror GitHub's but use `mr` terminology and
take a `--repo` argument that may be either a project path
(`group/subgroup/name`) or a numeric project ID.

#### `atc gitlab create-mr`

```
atc gitlab create-mr \
  --repo   group/project \
  --title  "Add login button" \
  --source feat/login-button \
  --target main \
  --body   "Implements the new login flow."
```

#### `atc gitlab get-mr`

```
atc gitlab get-mr --repo group/project --id 42
```

`--id` is the IID (project-scoped), not the global ID.

#### `atc gitlab list-mrs`

```
atc gitlab list-mrs --repo group/project --status merged
```

`--status`: `open` (default), `closed`, or `merged`. Note: when
`--status=closed` is used, merged MRs are excluded so the result is
the set of closed-but-not-merged MRs.

Returns: array of MR objects with fields `{iid, title, state, author,
source, target, url, created_at, updated_at, body, merge_status}`.

### Jira

#### `atc jira get-issue`

```
atc jira get-issue --ticket-id PROJ-123
```

Required: `--ticket-id` (e.g. `PROJ-123`).

The `description` field is the issue's body in **plain text** (or
markdown), converted from Jira's internal ADF JSON. Headings,
paragraphs, bullet/ordered lists, code blocks, tables, inline
links/marks, mentions, and emoji are all rendered.

Returns: `{key, summary, status, type, priority, project, assignee,
reporter, labels, description, created, updated, url}`.

#### `atc jira update-status`

Transition an issue to a new status by **name** (not ID).

```
atc jira update-status --ticket-id PROJ-123 --status "In Progress"
```

Required: `--ticket-id`, `--status` (case- and whitespace-insensitive).

Name matching is case-insensitive and collapses whitespace, so
`"in progress"`, `"In Progress"`, and `"In  Progress"` all match the
same transition. If the name doesn't match any available transition,
`atc` returns the list of valid statuses for that issue so the agent
can self-correct:

```
Error: unknown status 'In Review' for PROJ-123; valid: ['To Do', 'In Progress', 'Done']
```

Returns: `{key, status, transition_id}` on success.

#### `atc jira add-comment`

```
atc jira add-comment --ticket-id PROJ-123 --body "Picked up — will update by EOD."
```

Required: `--ticket-id`, `--body`. Plain text or markdown; Jira will
store it as ADF on read.

Returns: `{key, comment_id, url}` where `url` is a direct deep link to
the comment.

#### `atc jira create-issue`

```
atc jira create-issue \
  --project PROJ \
  --summary "Add password reset flow" \
  --description "Users need a way to reset their password via email." \
  --type Task
```

Required: `--project`, `--summary`, `--type` (`Task` | `Bug` | `Story`).
Optional: `--description` (plain text), `--mapping-file` (path to JSON).

**Custom fields via `--mapping-file`.** Any field not handled by a
flag goes through the mapping file. The file's top-level keys are
field names as Jira accepts them in the create payload — typically
custom field IDs like `customfield_10016`. Example:

```json
{
  "customfield_10016": 5,
  "customfield_10020": [{"key": "PROJ-1"}],
  "labels": ["frontend", "auth"]
}
```

Use `atc jira scan-fields` (below) to discover which custom fields
are available and what their IDs are.

When Jira rejects a create with a 400, `atc` surfaces the **single
most useful** field error from the response, not the full error blob:

```
Error: create issue rejected on field 'customfield_10016': Option 'red' is not valid
```

Returns: `{key, id, url}`.

#### `atc jira scan-fields`

Discover which custom fields are available for a project/issue-type
combination. The agent runs this once when building a `--mapping-file`
for `create-issue`.

```
# by project key
atc jira scan-fields --url-or-key PROJ

# by browse URL — the project key is extracted from the URL
atc jira scan-fields --url-or-key https://acme.atlassian.net/browse/PROJ-123

# for a different issue type
atc jira scan-fields --url-or-key PROJ --type Bug
```

Required: `--url-or-key`.
Optional: `--type` (default `Task`).

The command prefers Jira's `createmeta` endpoint (the authoritative
list of fields usable at create time). If your Jira Cloud instance
denies `createmeta` (some do), it falls back to scanning the most
recent issue in the project and reporting its custom fields, with
`"source": "issue_fallback"` in the response so the agent knows the
list may be incomplete.

Returns:

```json
{
  "project": "PROJ",
  "issue_type": "Task",
  "source": "createmeta",
  "custom_fields": [
    {
      "id": "customfield_10016",
      "name": "Story Points",
      "type": "number",
      "required": false,
      "allowed_values": null
    },
    {
      "id": "customfield_10020",
      "name": "Sprint",
      "type": "array",
      "required": false,
      "allowed_values": null
    }
  ]
}
```

For fallback runs, an additional `"sampled_issue"` field identifies
the issue used to discover the fields.

---

## Recipes

### Agent: list all open PRs touching a file

```bash
atc github list-prs --repo owner/name --status open \
  | jq '.[] | {number, title, source, target, author}'
```

### Agent: create a Jira ticket and link a PR to it

```bash
# 1. discover custom fields (run once per project)
atc jira scan-fields --url-or-key PROJ --type Task > fields.json

# 2. build mapping (e.g. assign to current sprint)
cat > mapping.json <<EOF
{
  "customfield_10020": [{"key": "PROJ-12"}],
  "labels": ["auto-created"]
}
EOF

# 3. create the issue
ISSUE=$(atc jira create-issue \
  --project PROJ \
  --summary "Bug: token refresh fails" \
  --description "Reproduced in staging. See PR linked in next step." \
  --type Bug \
  --mapping-file mapping.json)
echo "$ISSUE"   # {"key":"PROJ-456","id":12345,"url":"..."}

# 4. open a PR and reference the issue
atc github create-pr \
  --repo owner/name \
  --title "PROJ-456: fix token refresh" \
  --source fix/token-refresh \
  --target main \
  --body "Closes PROJ-456"
```

### Agent: move a Jira ticket to In Progress and comment

```bash
atc jira update-status --ticket-id PROJ-456 --status "In Progress"
atc jira add-comment --ticket-id PROJ-456 --body "Starting investigation."
```

### CI: enforce that PRs have a non-empty body

```bash
BODY=$(atc github get-pr --repo owner/name --id "$PR_NUMBER" | jq -r .body)
if [ -z "$BODY" ]; then
  echo "PR body is empty" >&2
  exit 1
fi
```

### Using the bundled binary in CI

```bash
# Fetch the binary from your artifact store
curl -sSL https://example.com/atc -o /usr/local/bin/atc
chmod +x /usr/local/bin/atc

# Inject secrets via the environment (no .env file needed)
GITHUB_TOKEN="$GH_TOKEN" atc github create-pr ...
```

---

## Bundled executable

To build a single-file binary (no Python install required on the
target):

```bash
pip install pyinstaller
python build.py --clean
# → dist/atc          (macOS / Linux)
# → dist/atc.exe      (Windows)
```

PyInstaller does not cross-compile — build on each target OS
separately. The binary is fully self-contained: it bundles Python,
Typer, PyGithub, python-gitlab, the `jira` client, `python-dotenv`,
and `.env.example`.

When the binary starts and can't find a `.env`, it prints a one-time
hint to stderr telling the user to copy `.env.example` to the
directory containing the binary. Suppress with `ATC_QUIET=1`.

### Using the binary

```bash
./dist/atc --help
cp .env.example .env       # place in the same dir as the binary
$EDITOR .env
./dist/atc github list-prs --repo owner/name --status open
```

Or skip the `.env` file entirely and pass tokens via the shell:

```bash
GITHUB_TOKEN=ghp_... ./dist/atc github list-prs --repo owner/name --status open
```

Build flags:

- `python build.py --clean` — wipe `build/` and `dist/` first.
- `python build.py --onedir` — emit a folder instead of a onefile
  binary. The current `atc.spec` is pinned to onefile; switch the EXE
  block to convert.

---

## Environment variables reference

| Variable | Scope | Default | Notes |
|---|---|---|---|
| `GITHUB_TOKEN` | auth | — (required) | GitHub PAT |
| `GITLAB_TOKEN` | auth | — (required) | GitLab PAT |
| `JIRA_SERVER_URL` | auth | — (required¹) | e.g. `https://acme.atlassian.net` |
| `JIRA_USER_EMAIL` | auth | — (required¹) | Atlassian account email |
| `JIRA_API_TOKEN` | auth | — (required¹) | API token from id.atlassian.com |
| `JIRA_PERSONAL_ACCESS_TOKEN` | auth | unset | Personal Access Token; when set, takes precedence over the email + token pair |
| `JIRA_API_VERSION` | auth | `2` | `2` \| `3` \| `latest`; `v2` etc. accepted |
| `ATC_NO_DOTENV` | runtime | unset | `1`/`true`/`yes`/`on` to skip `.env` loading |
| `ATC_QUIET` | runtime | unset | `1`/`true`/`yes`/`on` to suppress the first-run hint |

¹ Not required when `JIRA_PERSONAL_ACCESS_TOKEN` is set (PAT alone authenticates).

All `ATC_*` variables are also accepted in the form `ATC_<NAME>` for
consistency with the auth variables; lowercase and surrounding
whitespace are ignored.
