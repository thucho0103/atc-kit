"""Typer CLI: `atc <platform> <action> [options]`.

Wrapped in a top-level try/except so any unhandled exception still produces
the agent's expected one-liner error.
"""

from __future__ import annotations

import sys
from typing import Optional

import typer

from . import __version__
from .config import emit, fail, load_env_file
from .handlers import github as gh
from .handlers import gitlab as gl
from .handlers import jira as jr

# Side-effect: load .env into os.environ before any handler reads it.
load_env_file()

app = typer.Typer(
    name="atc",
    help="agent-tool-cli: minimal GitHub/GitLab/Jira surface for AI agents.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,  # we own error formatting
)

github_app = typer.Typer(help="GitHub operations.", no_args_is_help=True)
gitlab_app = typer.Typer(help="GitLab operations.", no_args_is_help=True)
jira_app = typer.Typer(help="Jira operations.", no_args_is_help=True)
app.add_typer(github_app, name="github")
app.add_typer(gitlab_app, name="gitlab")
app.add_typer(jira_app, name="jira")


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """atc — agent-tool-cli."""


# --- GitHub ---------------------------------------------------------------

@github_app.command("create-pr")
def gh_create_pr(
    repo: str = typer.Option(..., help="owner/name"),
    title: str = typer.Option(..., help="PR title"),
    source: str = typer.Option(..., help="source branch"),
    target: str = typer.Option(..., help="target branch"),
    body: str = typer.Option("", help="PR description (markdown)"),
) -> None:
    """Create a GitHub pull request."""
    emit(gh.create_pr(repo, title, source, target, body))


@github_app.command("get-pr")
def gh_get_pr(
    repo: str = typer.Option(..., help="owner/name"),
    id: int = typer.Option(..., help="PR number"),
) -> None:
    """Fetch a single PR by number."""
    emit(gh.get_pr(repo, id))


@github_app.command("list-prs")
def gh_list_prs(
    repo: str = typer.Option(..., help="owner/name"),
    status: str = typer.Option("open", help="open | closed | merged"),
) -> None:
    """List pull requests in a repo."""
    emit(gh.list_prs(repo, status))


# --- GitLab ---------------------------------------------------------------

@gitlab_app.command("create-mr")
def gl_create_mr(
    repo: str = typer.Option(..., help="project path or numeric ID"),
    title: str = typer.Option(..., help="MR title"),
    source: str = typer.Option(..., help="source branch"),
    target: str = typer.Option(..., help="target branch"),
    body: str = typer.Option("", help="MR description"),
) -> None:
    """Create a GitLab merge request."""
    emit(gl.create_mr(repo, title, source, target, body))


@gitlab_app.command("get-mr")
def gl_get_mr(
    repo: str = typer.Option(..., help="project path or numeric ID"),
    id: int = typer.Option(..., help="MR IID"),
) -> None:
    """Fetch a single MR by IID."""
    emit(gl.get_mr(repo, id))


@gitlab_app.command("list-mrs")
def gl_list_mrs(
    repo: str = typer.Option(..., help="project path or numeric ID"),
    status: str = typer.Option("open", help="open | closed | merged"),
) -> None:
    """List MRs in a project."""
    emit(gl.list_mrs(repo, status))


# --- Jira -----------------------------------------------------------------

@jira_app.command("get-issue")
def jr_get_issue(
    ticket_id: str = typer.Option(..., help="e.g. PROJ-123"),
) -> None:
    """Fetch a Jira issue (ADF description → plain text)."""
    emit(jr.get_issue(ticket_id))


@jira_app.command("update-status")
def jr_update_status(
    ticket_id: str = typer.Option(..., help="e.g. PROJ-123"),
    status: str = typer.Option(..., help='Target status name, e.g. "In Progress"'),
) -> None:
    """Transition an issue to a new status by name."""
    emit(jr.update_status(ticket_id, status))


@jira_app.command("add-comment")
def jr_add_comment(
    ticket_id: str = typer.Option(..., help="e.g. PROJ-123"),
    body: str = typer.Option(..., help="Comment body"),
) -> None:
    """Add a comment to an issue."""
    emit(jr.add_comment(ticket_id, body))


@jira_app.command("create-issue")
def jr_create_issue(
    project: str = typer.Option(..., help="Project key, e.g. PROJ"),
    summary: str = typer.Option(..., help="Issue summary"),
    description: str = typer.Option("", help="Issue description (plain text)"),
    type: str = typer.Option(..., help="Task | Bug | Story"),
    mapping_file: Optional[str] = typer.Option(None, "--mapping-file", help="JSON file with custom fields"),
) -> None:
    """Create a Jira issue; custom fields can be supplied via --mapping-file."""
    emit(jr.create_issue(project, summary, description, type, mapping_file))


@jira_app.command("scan-fields")
def jr_scan_fields(
    url_or_key: str = typer.Option(
        ...,
        help="Project key (PROJ) or browse URL (https://x.atlassian.net/browse/PROJ-123)",
    ),
    type: str = typer.Option("Task", help="Issue type to scan for"),
) -> None:
    """List custom fields available for a project/issue-type combo."""
    emit(jr.scan_fields(url_or_key, type))


def _run() -> None:
    """Top-level entry that converts unexpected exceptions into agent errors."""
    try:
        app()
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 — last-resort safety net
        # Suppress traceback; the handler layer should have caught everything,
        # but if something slipped through, emit a one-liner.
        fail(f"unexpected: {e}")


if __name__ == "__main__":
    _run()
