"""Jira handlers. Convert ADF to text, map status names to transition IDs,
support custom fields via mapping JSON."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

from jira import JIRA, JIRAError
from jira.resources import Issue

from ..adf import adf_to_markdown
from ..config import fail, get_jira_api_version, get_jira_email, get_jira_pat, get_jira_server, get_jira_token


# --- Client ----------------------------------------------------------------

def _client() -> JIRA:
    pat = get_jira_pat()
    kwargs: Dict[str, Any] = {
        "server": get_jira_server(),
        "rest_api_version": get_jira_api_version(),
    }
    if pat:
        kwargs["token_auth"] = pat
    else:
        kwargs["basic_auth"] = (get_jira_email(), get_jira_token())
    try:
        return JIRA(**kwargs)
    except JIRAError as e:
        fail(f"jira auth failed: {e.text or e}")


# --- Field projection ------------------------------------------------------

def _clean(value: Any) -> Any:
    """Strip empty strings / None so the JSON stays terse."""
    if value is None or value == "" or value == [] or value == {}:
        return None
    return value


def _issue_to_dict(issue: Issue) -> Dict[str, Any]:
    fields = issue.fields
    status = fields.status
    issuetype = fields.issuetype
    priority = fields.priority
    project = fields.project
    assignee = fields.assignee
    reporter = fields.reporter

    return {
        "key": issue.key,
        "summary": fields.summary,
        "status": status.name if status else None,
        "type": issuetype.name if issuetype else None,
        "priority": priority.name if priority else None,
        "project": project.key if project else None,
        "assignee": assignee.displayName if assignee else None,
        "reporter": reporter.displayName if reporter else None,
        "labels": list(fields.labels or []),
        "description": adf_to_markdown(fields.description),
        "created": _clean(fields.created),
        "updated": _clean(fields.updated),
        "url": f"{get_jira_server()}/browse/{issue.key}",
    }


# --- get-issue -------------------------------------------------------------

def get_issue(ticket_id: str) -> Dict[str, Any]:
    j = _client()
    try:
        issue = j.issue(ticket_id)
    except JIRAError as e:
        if e.status_code == 404:
            fail(f"issue not found: {ticket_id}")
        fail(f"get issue failed: {e.text or e}")
    return _issue_to_dict(issue)


# --- update-status ---------------------------------------------------------

def _normalize(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def update_status(ticket_id: str, status: str) -> Dict[str, Any]:
    j = _client()
    try:
        issue = j.issue(ticket_id)
        transitions = j.transitions(issue)
    except JIRAError as e:
        if e.status_code == 404:
            fail(f"issue not found: {ticket_id}")
        fail(f"update status failed: {e.text or e}")

    target = _normalize(status)
    for t in transitions:
        if _normalize(t.get("name", "")) == target:
            try:
                j.transition_issue(issue, t["id"])
            except JIRAError as e:
                fail(f"transition failed: {e.text or e}")
            return {"key": issue.key, "status": status, "transition_id": t["id"]}

    # No exact match — list valid options for the agent to self-correct.
    valid = [t.get("name") for t in transitions]
    fail(f"unknown status '{status}' for {ticket_id}; valid: {valid}")


# --- add-comment -----------------------------------------------------------

def add_comment(ticket_id: str, body: str) -> Dict[str, Any]:
    j = _client()
    try:
        issue = j.issue(ticket_id)
        comment = j.add_comment(issue, body)
    except JIRAError as e:
        if e.status_code == 404:
            fail(f"issue not found: {ticket_id}")
        fail(f"add comment failed: {e.text or e}")
    return {"key": issue.key, "comment_id": comment.id, "url": f"{get_jira_server()}/browse/{issue.key}?focusedCommentId={comment.id}"}


# --- create-issue ----------------------------------------------------------

def _load_mapping(path: Optional[str]) -> Dict[str, Any]:
    if not path:
        return {}
    if not os.path.isfile(path):
        fail(f"mapping file not found: {path}")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except json.JSONDecodeError as e:
        fail(f"mapping file is not valid JSON: {e}")


def create_issue(
    project: str,
    summary: str,
    description: str,
    issue_type: str,
    mapping_file: Optional[str] = None,
) -> Dict[str, Any]:
    j = _client()
    extras = _load_mapping(mapping_file)
    fields: Dict[str, Any] = {
        "project": {"key": project},
        "summary": summary,
        "issuetype": {"name": issue_type},
    }
    if description:
        # Create accepts plain text; Jira stores it as ADF on read.
        fields["description"] = description
    fields.update(extras)

    try:
        issue = j.create_issue(fields=fields)
    except JIRAError as e:
        # Surface the single most useful field error, not the full response.
        if e.status_code == 400:
            text = e.text or ""
            try:
                errs = json.loads(text).get("errors", {})
            except json.JSONDecodeError:
                errs = {}
            if errs:
                first_field, first_msg = next(iter(errs.items()))
                fail(f"create issue rejected on field '{first_field}': {first_msg}")
            fail(f"create issue rejected: {text[:200]}")
        if e.status_code == 404:
            fail(f"project not found or no create permission: {project}")
        fail(f"create issue failed: {e.text or e}")

    return {
        "key": issue.key,
        "id": issue.id,
        "url": f"{get_jira_server()}/browse/{issue.key}",
    }


# --- scan-fields -----------------------------------------------------------

_TICKET_URL_RE = re.compile(r"/browse/([A-Z][A-Z0-9_]+-\d+)", re.IGNORECASE)
_PROJECT_KEY_RE = re.compile(r"^([A-Z][A-Z0-9_]+)$")


def _extract_project_key(value: str) -> str:
    m = _TICKET_URL_RE.search(value)
    if m:
        # The URL form may carry a ticket; we still need the *project* key, so
        # strip the trailing -NN.
        return m.group(1).rsplit("-", 1)[0]
    m = _PROJECT_KEY_RE.match(value.strip().upper())
    if m:
        return m.group(1)
    fail(f"could not extract project key from: {value}")


def _scandesc(issue: Issue) -> List[Dict[str, str]]:
    """Custom fields seen on a real issue (createmeta can be empty/denied)."""
    out: List[Dict[str, str]] = []
    fields = issue.raw.get("fields", {})
    for fkey, fval in fields.items():
        if not fkey.startswith("customfield_"):
            continue
        # Display name lives on the Issue type's field scheme; try to resolve.
        name = ""
        try:
            name = issue.get_field(fkey)  # may throw for unknown
        except Exception:
            name = ""
        out.append({"id": fkey, "name": name or fkey})
    return out


def scan_fields(url_or_key: str, issue_type: str = "Task") -> List[Dict[str, Any]]:
    """Return available custom fields for a project/issue-type combo.

    Tries `createmeta` first (Jira Cloud), then falls back to scanning the
    most recent issue in the project.
    """
    project_key = _extract_project_key(url_or_key)
    j = _client()

    # 1) createmeta — authoritative list of fields usable at create-time.
    try:
        meta = j.createmeta(
            projectKeys=project_key,
            issuetypeNames=issue_type,
            expand="projects.issuetypes.fields",
        )
        projects = meta.get("projects") or []
        if projects:
            types = projects[0].get("issuetypes") or []
            if types:
                fields = types[0].get("fields", {}) or {}
                custom: List[Dict[str, Any]] = []
                for fkey, fdef in fields.items():
                    if not fkey.startswith("customfield_"):
                        continue
                    custom.append({
                        "id": fkey,
                        "name": fdef.get("name", ""),
                        "type": (fdef.get("schema") or {}).get("type", ""),
                        "required": bool(fdef.get("required", False)),
                        "allowed_values": [
                            v.get("value", v.get("name"))
                            for v in (fdef.get("allowedValues") or [])
                        ] or None,
                    })
                return {
                    "project": project_key,
                    "issue_type": issue_type,
                    "source": "createmeta",
                    "custom_fields": custom,
                }
    except JIRAError as e:
        # createmeta is restricted on some Jira Cloud instances — fall through.
        if e.status_code not in (401, 403, 404):
            fail(f"scan-fields failed: {e.text or e}")

    # 2) Fallback: probe the most recent issue in the project.
    try:
        recent = j.search_issues(
            f"project = {project_key} ORDER BY created DESC",
            maxResults=1,
        )
    except JIRAError as e:
        fail(f"scan-fields fallback failed: {e.text or e}")

    if not recent:
        return {"project": project_key, "issue_type": issue_type, "source": "fallback", "custom_fields": []}

    issue = recent[0]
    custom = _scandesc(issue)
    # Deduplicate by id, keeping the first name we saw.
    seen: Dict[str, Dict[str, str]] = {}
    for cf in custom:
        seen.setdefault(cf["id"], cf)
    return {
        "project": project_key,
        "issue_type": issue_type,
        "source": "issue_fallback",
        "sampled_issue": issue.key,
        "custom_fields": list(seen.values()),
    }
