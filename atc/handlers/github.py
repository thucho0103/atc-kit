"""GitHub handlers. Return trimmed dicts; rely on `config.fail` for errors."""

from __future__ import annotations

from typing import Any, Dict, List

from github import Github, GithubException
from github.Auth import Token

from ..config import fail, get_github_token


def _client() -> Github:
    return Github(auth=Token(get_github_token()))


def _pr_to_dict(pr: Any) -> Dict[str, Any]:
    return {
        "number": pr.number,
        "title": pr.title,
        "state": pr.state,
        "draft": pr.draft,
        "merged": getattr(pr, "merged", False),
        "author": pr.user.login if pr.user else None,
        "source": pr.head.ref,
        "target": pr.base.ref,
        "url": pr.html_url,
        "created_at": pr.created_at.isoformat() if pr.created_at else None,
        "updated_at": pr.updated_at.isoformat() if pr.updated_at else None,
        "body": (pr.body or "").strip(),
    }


def _resolve_repo(client: Github, repo: str):
    try:
        return client.get_repo(repo)
    except GithubException as e:
        if e.status == 404:
            fail(f"repo not found or not accessible: {repo}")
        fail(f"github API error: {e.data.get('message', str(e))}")


def create_pr(repo: str, title: str, source: str, target: str, body: str) -> Dict[str, Any]:
    gh = _client()
    r = _resolve_repo(gh, repo)
    try:
        pr = r.create_pull(title=title, body=body, head=source, base=target)
    except GithubException as e:
        msg = e.data.get("message", "") if hasattr(e, "data") and isinstance(e.data, dict) else str(e)
        if "pull request already exists" in msg.lower():
            fail(f"PR already exists for {source} → {target}")
        if "not found" in msg.lower():
            fail(f"branch not found: {source} or {target}")
        fail(f"create PR failed: {msg}")
    return _pr_to_dict(pr)


def get_pr(repo: str, pr_id: int) -> Dict[str, Any]:
    gh = _client()
    r = _resolve_repo(gh, repo)
    try:
        pr = r.get_pull(pr_id)
    except GithubException as e:
        if e.status == 404:
            fail(f"PR #{pr_id} not found in {repo}")
        fail(f"github API error: {e.data.get('message', str(e))}")
    return _pr_to_dict(pr)


def list_prs(repo: str, status: str) -> List[Dict[str, Any]]:
    state_map = {"open": "open", "closed": "closed", "merged": "closed"}
    if status not in state_map:
        fail(f"invalid status '{status}'; use open, closed, or merged")
    gh = _client()
    r = _resolve_repo(gh, repo)
    pulls = r.get_pulls(state=state_map[status])
    out: List[Dict[str, Any]] = []
    for pr in pulls:
        if status == "merged" and not getattr(pr, "merged", False):
            continue
        out.append(_pr_to_dict(pr))
    return out
