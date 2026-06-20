"""GitLab handlers. Return trimmed dicts."""

from __future__ import annotations

from typing import Any, Dict, List, Union

import gitlab
from gitlab.exceptions import GitlabError, GitlabGetError

from ..config import fail, get_gitlab_token, get_gitlab_url


def _client() -> gitlab.Gitlab:
    return gitlab.Gitlab(url=get_gitlab_url(), private_token=get_gitlab_token())


def _resolve_project(gl: gitlab.Gitlab, repo: str):
    try:
        return gl.projects.get(repo)
    except GitlabGetError as e:
        if e.response_code == 404:
            fail(f"project not found or not accessible: {repo}")
        fail(f"gitlab API error: {e.error_message or e}")


def _mr_to_dict(mr: Any) -> Dict[str, Any]:
    return {
        "iid": mr.iid,
        "title": mr.title,
        "state": mr.state,
        "author": mr.author.get("username") if mr.author else None,
        "source": mr.source_branch,
        "target": mr.target_branch,
        "url": mr.web_url,
        "created_at": mr.created_at,
        "updated_at": mr.updated_at,
        "body": (mr.description or "").strip(),
        "merge_status": mr.merge_status,
    }


def create_mr(repo: str, title: str, source: str, target: str, body: str) -> Dict[str, Any]:
    gl = _client()
    project = _resolve_project(gl, repo)
    try:
        mr = project.mergerequests.create({
            "source_branch": source,
            "target_branch": target,
            "title": title,
            "description": body,
        })
    except GitlabError as e:
        msg = (e.error_message or "").lower() if hasattr(e, "error_message") else str(e).lower()
        if "another open merge request" in msg or "already exists" in msg:
            fail(f"MR already exists for {source} → {target}")
        if "not found" in msg or "404" in msg:
            fail(f"branch not found: {source} or {target}")
        fail(f"create MR failed: {e.error_message or e}")
    return _mr_to_dict(mr)


def get_mr(repo: str, mr_id: Union[int, str]) -> Dict[str, Any]:
    gl = _client()
    project = _resolve_project(gl, repo)
    try:
        mr = project.mergerequests.get(mr_id)
    except GitlabGetError as e:
        if e.response_code == 404:
            fail(f"MR !{mr_id} not found in {repo}")
        fail(f"gitlab API error: {e.error_message or e}")
    return _mr_to_dict(mr)


def list_mrs(repo: str, status: str) -> List[Dict[str, Any]]:
    if status not in {"open", "closed", "merged"}:
        fail(f"invalid status '{status}'; use open, closed, or merged")
    gl = _client()
    project = _resolve_project(gl, repo)
    state = "merged" if status == "merged" else status
    try:
        mrs = project.mergerequests.list(state=state, get_all=False)
    except GitlabError as e:
        fail(f"list MRs failed: {e.error_message or e}")
    out: List[Dict[str, Any]] = []
    for mr in mrs:
        if status == "closed" and getattr(mr, "state", "") == "merged":
            continue
        out.append(_mr_to_dict(mr))
    return out
