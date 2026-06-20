"""Centralized env-var config and error helpers.

Agent contract:
- No tracebacks escape. Every failure funnels through `fail()` → prints
  `Error: <reason>` and exits 1.
- Output is always JSON or plain text — never rich UI.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

try:  # python-dotenv is the only optional dep
    from dotenv import load_dotenv as _load_dotenv
except ImportError:  # pragma: no cover
    _load_dotenv = None  # type: ignore[assignment]


def _bundle_root() -> Optional[Path]:
    """If running under PyInstaller, return the dir containing the binary.

    PyInstaller extracts code to a temp `_MEIPASS` dir at runtime, so
    `__file__` no longer points to the user's install location. The
    executable itself sits next to whatever `.env` the user created.
    """
    meipass = os.environ.get("_MEIPASS")
    if meipass:
        return Path(meipass)
    # `sys.frozen` is set by PyInstaller and cx_Freeze.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def _hint_no_env() -> None:
    """One-shot stderr nudge when no .env is found in a frozen binary.

    Tells the user where to copy `.env.example` from. Suppressed on
    subsequent calls within the same process to avoid noise.
    """
    if os.environ.get("ATC_HINTED"):
        return
    if not _bundle_root():
        return  # dev mode — no hint needed
    os.environ["ATC_HINTED"] = "1"
    # Stderr so it doesn't pollute JSON-on-stdout contract.
    print(
        "Hint: no .env found. Copy .env.example from the bundle "
        "to the directory containing the binary, fill in your tokens, "
        "or set env vars directly. Set ATC_QUIET=1 to suppress this hint.",
        file=sys.stderr,
    )


def load_env_file(path: str | os.PathLike[str] = ".env", override: bool = False) -> bool:
    """Load a .env file into os.environ. Returns True if loaded.

    Lookup order (first hit wins unless `override=True`):
      1. <path> if absolute or exists
      2. <cwd>/.env
      3. <exec-dir>/.env   (frozen binary)
      4. <package-parent>/.env   (dev mode)
    Real environment variables always take precedence over .env values
    unless `override=True` is passed.
    """
    if _load_dotenv is None:
        return False
    if os.environ.get("ATC_NO_DOTENV", "").strip().lower() in {"1", "true", "yes", "on"}:
        return False
    if os.environ.get("ATC_QUIET", "").strip().lower() in {"1", "true", "yes", "on"}:
        os.environ["ATC_HINTED"] = "1"  # suppress hint
    p = Path(path)
    candidates: list[Path] = []
    if p.is_absolute() or p.exists():
        candidates.append(p)
    else:
        candidates.append(Path.cwd() / ".env")
        bundle = _bundle_root()
        if bundle is not None:
            candidates.append(bundle / ".env")
        # Walk up from the package to find a .env (handles `python -m atc`
        # invoked from anywhere in dev mode).
        here = Path(__file__).resolve().parent
        for ancestor in [here.parent, *here.parents]:
            candidate = ancestor / ".env"
            if candidate.exists():
                candidates.append(candidate)
                break
    for c in candidates:
        if c.exists():
            return _load_dotenv(c, override=override)
    _hint_no_env()
    return False


def fail(reason: str) -> "NoReturn":
    """Print a one-line error and exit 1. NEVER raise from this."""
    print(f"Error: {reason}")
    sys.exit(1)


def emit(data: Any) -> None:
    """Print data as compact JSON (or raw if already a string)."""
    if isinstance(data, str):
        print(data)
    else:
        print(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


# --- Env config ------------------------------------------------------------


def get_github_token() -> str:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        fail("GITHUB_TOKEN is not set")
    return token  # type: ignore[return-value]


def get_gitlab_token() -> str:
    token = os.environ.get("GITLAB_TOKEN")
    if not token:
        fail("GITLAB_TOKEN is not set")
    return token  # type: ignore[return-value]


def get_gitlab_url() -> str:
    return os.environ.get("GITLAB_URL", "https://gitlab.com")


def get_jira_server() -> str:
    url = os.environ.get("JIRA_SERVER_URL")
    if not url:
        fail("JIRA_SERVER_URL is not set")
    return url.rstrip("/")


def get_jira_pat() -> Optional[str]:
    """Return the Jira Personal Access Token, or None if not set.

    When set, takes precedence over the email + API token pair. See
    https://id.atlassian.com/manage-profile/security/api-tokens.
    """
    pat = os.environ.get("JIRA_PERSONAL_ACCESS_TOKEN")
    return pat.strip() if pat and pat.strip() else None


def get_jira_email() -> str:
    if get_jira_pat():
        return ""  # unused when PAT auth is in play
    email = os.environ.get("JIRA_USER_EMAIL")
    if not email:
        fail("JIRA_USER_EMAIL is not set (or set JIRA_PERSONAL_ACCESS_TOKEN)")
    return email  # type: ignore[return-value]


def get_jira_token() -> str:
    if get_jira_pat():
        return ""  # unused when PAT auth is in play
    token = os.environ.get("JIRA_API_TOKEN")
    if not token:
        fail("JIRA_API_TOKEN is not set (or set JIRA_PERSONAL_ACCESS_TOKEN)")
    return token  # type: ignore[return-value]


_JIRA_API_VERSION_DEFAULT = "2"
_JIRA_API_VERSION_ALLOWED = {"2", "3", "latest"}


def get_jira_api_version() -> str:
    """Return the Jira REST API version. Defaults to v2 (Cloud default).

    Jira Cloud still ships v2 as the canonical API. v3 is available behind
    the same `/rest/api/{ver}/` base. `latest` follows whatever Atlassian
    currently advertises (Jira DC only — Cloud ignores it on most endpoints).
    """
    raw = (os.environ.get("JIRA_API_VERSION") or _JIRA_API_VERSION_DEFAULT).strip().lower()
    # Accept "v2", "2", "V3", "latest", etc.
    raw = raw[1:] if raw.startswith("v") else raw
    if raw not in _JIRA_API_VERSION_ALLOWED:
        fail(
            f"invalid JIRA_API_VERSION '{raw}'; allowed: "
            f"{sorted(_JIRA_API_VERSION_ALLOWED)}"
        )
    return raw
