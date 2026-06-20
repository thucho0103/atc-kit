# `atc` — agent reference

Optimized for LLM consumption. Read this once to learn the rules; look up
individual commands as needed. If you only have budget for one section,
read [Contract](#contract).

## Contents

- [Contract](#contract)
- [Auth setup](#auth-setup)
- [Commands](#commands)
  - [github create-pr](#github-create-pr)
  - [github get-pr](#github-get-pr)
  - [github list-prs](#github-list-prs)
  - [gitlab create-mr](#gitlab-create-mr)
  - [gitlab get-mr](#gitlab-get-mr)
  - [gitlab list-mrs](#gitlab-list-mrs)
  - [jira get-issue](#jira-get-issue)
  - [jira update-status](#jira-update-status)
  - [jira add-comment](#jira-add-comment)
  - [jira create-issue](#jira-create-issue)
  - [jira scan-fields](#jira-scan-fields)
- [Errors](#errors)

---

## Contract

`atc` is a CLI. Invoke it as a subprocess. Read its stdout for results,
stderr for errors. Every command follows the same rules.

**Exit codes**

- `0` → success. Stdout is the result.
- `1` → failure. Stderr is `Error: <reason>`. Stdout may be empty.

**Output formats**

- Single entity → `object` (one line of compact JSON).
- Multiple entities → `array<object>` (compact JSON).
- Strings → raw text (used for some error/success messages).

Compact JSON: no spaces, `ensure_ascii=False`, single trailing newline
from `print()`. Parse it directly; do not pretty-print.

**No tracebacks.** Never. If you see a stack trace, the `atc` binary is
broken — file a bug.

**Trimming.** Empty strings, `null`, and empty arrays/objects are
dropped from responses. Don't add defensive `if 'x' in result` checks
for missing fields that would always be present.

**Idempotency.** None of the mutating commands (`create-pr`, `create-mr`,
`update-status`, `add-comment`, `create-issue`) are idempotent. Check
existence first or be prepared to handle the "already exists" error.

## Auth setup

`atc` reads tokens from environment variables. They are usually loaded
from a `.env` file automatically. Required variables:

| Platform | Variable |
|---|---|
| GitHub | `GITHUB_TOKEN` |
| GitLab | `GITLAB_TOKEN`, optional `GITLAB_URL` (default `https://gitlab.com`) |
| Jira | `JIRA_SERVER_URL`, `JIRA_USER_EMAIL`, `JIRA_API_TOKEN`, optional `JIRA_PERSONAL_ACCESS_TOKEN` (takes precedence over email+token), optional `JIRA_API_VERSION` (default `2`) |

For Jira, **prefer `JIRA_PERSONAL_ACCESS_TOKEN`** over the email+token pair when possible: it carries expiry, scoped permissions, and an audit trail. Set either `JIRA_PERSONAL_ACCESS_TOKEN` alone, or `JIRA_USER_EMAIL` + `JIRA_API_TOKEN` — never both. If both are set, PAT wins.

Before calling any `atc` command, verify the relevant env vars are set
(typically by inspecting `.env` or asking the user to confirm).

If a command fails with `Error: <TOKEN> is not set`, the user has not
configured auth for that platform. Ask them to fill in `.env`.

---

## Commands

General syntax: `atc <platform> <action> [--flag value]...`

All flags are required unless marked optional.

### github create-pr

```
atc github create-pr --repo OWNER/NAME --title TEXT --source BRANCH --target BRANCH [--body TEXT]
```

| Flag | Required | Notes |
|---|---|---|
| `--repo` | yes | `owner/name` |
| `--title` | yes | |
| `--source` | yes | head branch |
| `--target` | yes | base branch |
| `--body` | no | markdown; default empty |

Returns:

```json
{"number":42,"title":"Add login button","state":"open","draft":false,"merged":false,"author":"octocat","source":"feat/login","target":"main","url":"https://github.com/octocat/Hello-World/pull/42","created_at":"2025-11-04T12:34:56Z","updated_at":"2025-11-04T12:34:56Z","body":"Implements the new flow."}
```

Errors: `PR already exists for <source> → <target>` | `branch not found: <source> or <target>` | `repo not found or not accessible: <repo>` | `github API error: <msg>`.

### github get-pr

```
atc github get-pr --repo OWNER/NAME --id NUMBER
```

Returns: same shape as `create-pr` (single object).

Errors: `PR #<n> not found in <repo>` | `github API error: <msg>`.

### github list-prs

```
atc github list-prs --repo OWNER/NAME [--status open|closed|merged]
```

`--status` default: `open`. `merged` returns only PRs with `merged=true` (filters out closed-but-not-merged).

Returns: array of `create-pr` shape. May be empty.

### gitlab create-mr

```
atc gitlab create-mr --repo PATH_OR_ID --title TEXT --source BRANCH --target BRANCH [--body TEXT]
```

`--repo` is the project path (`group/sub/name`) or numeric project ID.

Returns:

```json
{"iid":12,"title":"Add login button","state":"opened","author":"alice","source":"feat/login","target":"main","url":"https://gitlab.com/group/proj/-/merge_requests/12","created_at":"2025-11-04T12:34:56.123Z","updated_at":"2025-11-04T12:34:56.123Z","body":"","merge_status":"unchecked"}
```

Errors: `MR already exists for <source> → <target>` | `branch not found: <source> or <target>` | `project not found or not accessible: <repo>` | `gitlab API error: <msg>`.

### gitlab get-mr

```
atc gitlab get-mr --repo PATH_OR_ID --id IID
```

`--id` is the project-scoped IID (the number shown in the GitLab UI), not the global ID.

Returns: same shape as `create-mr`.

### gitlab list-mrs

```
atc gitlab list-mrs --repo PATH_OR_ID [--status open|closed|merged]
```

`--status` default: `open`. `closed` returns closed-but-not-merged MRs; `merged` returns only merged MRs.

Returns: array of `create-mr` shape.

### jira get-issue

```
atc jira get-issue --ticket-id PROJ-123
```

The `description` field is plain text/markdown (converted from Jira's internal ADF).

Returns:

```json
{"key":"PROJ-123","summary":"Bug: token refresh fails","status":"In Progress","type":"Bug","priority":"High","project":"PROJ","assignee":"Alice","reporter":"Bob","labels":["auth"],"description":"Steps:\n1. Log in\n2. Wait 1h\n3. Refresh\n\nExpected: ...","created":"2025-11-01T09:00:00.000+0000","updated":"2025-11-04T12:34:56.000+0000","url":"https://acme.atlassian.net/browse/PROJ-123"}
```

Errors: `issue not found: <ticket-id>` | `jira auth failed: <msg>` | `get issue failed: <msg>`.

### jira update-status

```
atc jira update-status --ticket-id PROJ-123 --status "In Progress"
```

Status name matching is **case-insensitive and whitespace-collapsing** —
`"in progress"`, `"In Progress"`, and `"In  Progress"` all match. On
mismatch, the error lists the valid statuses for the issue so you can
self-correct.

Returns: `{"key":"PROJ-123","status":"In Progress","transition_id":"11"}`

Errors:

- `unknown status '<name>' for <ticket-id>; valid: ['To Do', 'In Progress', 'Done']` — status name not in this issue's transitions. **Use the listed valid statuses; do not retry with the same name.**
- `transition failed: <msg>` — transition ID is reachable but the API rejected it.
- `issue not found: <ticket-id>`.

### jira add-comment

```
atc jira add-comment --ticket-id PROJ-123 --body "Picked up — will update by EOD."
```

Body is plain text; Jira stores it as ADF internally.

Returns: `{"key":"PROJ-123","comment_id":"10001","url":"https://acme.atlassian.net/browse/PROJ-123?focusedCommentId=10001"}`

Errors: `issue not found: <ticket-id>` | `add comment failed: <msg>`.

### jira create-issue

```
atc jira create-issue --project PROJ --summary TEXT [--description TEXT] --type Task|Bug|Story [--mapping-file PATH]
```

| Flag | Required | Notes |
|---|---|---|
| `--project` | yes | project key |
| `--summary` | yes | |
| `--description` | no | plain text; default empty |
| `--type` | yes | `Task` \| `Bug` \| `Story` |
| `--mapping-file` | no | path to a JSON file with extra fields, see below |

`--mapping-file` lets you pass custom fields and any field the CLI
doesn't expose via flags. Top-level keys go straight into Jira's create
payload.

Example `mapping.json`:

```json
{
  "customfield_10016": 5,
  "customfield_10020": [{"key": "PROJ-12"}],
  "labels": ["auto-created", "auth"]
}
```

Discover field IDs with [`jira scan-fields`](#jira-scan-fields).

Returns: `{"key":"PROJ-456","id":12345,"url":"https://acme.atlassian.net/browse/PROJ-456"}`

Errors:

- `create issue rejected on field '<id>': <msg>` — Jira returned 400 with a specific field error. The first field error is surfaced. Fix the value in your `--mapping-file` and retry.
- `create issue rejected: <text>` — generic 400 without field detail.
- `project not found or no create permission: <project>`.
- `mapping file not found: <path>` | `mapping file is not valid JSON: <msg>`.

### jira scan-fields

```
atc jira scan-fields --url-or-key PROJ_OR_URL [--type Task|Bug|Story]
```

`--url-or-key` accepts either a project key (`PROJ`) or a browse URL
(`https://acme.atlassian.net/browse/PROJ-123` — the project key is
extracted). `--type` default: `Task`.

Tries Jira's `createmeta` first (authoritative list of fields available
at create time). If that endpoint is denied (some Jira Cloud instances
restrict it), falls back to scanning the most recent issue in the
project. The `source` field in the response tells you which path was
taken.

Returns (createmeta path):

```json
{"project":"PROJ","issue_type":"Task","source":"createmeta","custom_fields":[{"id":"customfield_10016","name":"Story Points","type":"number","required":false,"allowed_values":null},{"id":"customfield_10020","name":"Sprint","type":"array","required":false,"allowed_values":null}]}
```

Returns (fallback path):

```json
{"project":"PROJ","issue_type":"Task","source":"issue_fallback","sampled_issue":"PROJ-99","custom_fields":[{"id":"customfield_10016","name":"Story Points"}]}
```

Fallback shape omits `type` / `required` / `allowed_values` since those
aren't recoverable from a sample issue. `custom_fields` is empty if the
project has no issues yet.

Errors: `could not extract project key from: <value>` | `scan-fields failed: <msg>`.

---

## Errors

All errors are written to stderr as a single line:

```
Error: <reason>
```

The exit code is always `1`. Reasons you will encounter:

| Reason | Cause | Recovery |
|---|---|---|
| `<TOKEN> is not set` | env var missing | ask user to populate `.env` (for Jira, `JIRA_PERSONAL_ACCESS_TOKEN` is a valid substitute for `JIRA_USER_EMAIL` + `JIRA_API_TOKEN`) |
| `repo not found or not accessible: <repo>` | bad path, no access, or no token | check path and token scope |
| `PR/MR already exists for <src> → <tgt>` | open PR/MR with same branches | fetch existing one or use different target |
| `branch not found: <src> or <tgt>` | branch doesn't exist or no access | verify branches; push if local |
| `PR/MR #<n> not found in <repo>` | wrong number or repo | verify both |
| `issue not found: <key>` | wrong key, deleted, or no access | verify key |
| `unknown status '<name>' for <key>; valid: [...]` | status name not in transitions | use one of the listed names |
| `create issue rejected on field '<id>': <msg>` | bad custom-field value | fix mapping file and retry |
| `project not found or no create permission: <proj>` | wrong key or missing permission | verify key, ask admin for rights |
| `mapping file not found: <path>` | bad `--mapping-file` path | check path |
| `mapping file is not valid JSON: <msg>` | malformed JSON | fix the file |
| `jira auth failed: <msg>` | wrong email/token/PAT/URL | verify Jira credentials; try switching between PAT and email+token pair |
| `invalid JIRA_API_VERSION '<v>'; allowed: ['2','3','latest']` | bad env var | set to one of the allowed values |
| `github API error: <msg>` / `gitlab API error: <msg>` | any other upstream error | read msg, may indicate rate limit, permission, or transient failure |

**Rule:** parse stderr, extract the message after `Error: `. If the
message matches a known pattern, retry with the indicated correction.
Otherwise, surface the error to the user without modifying the request.
