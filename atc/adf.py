"""Convert Jira ADF (Atlassian Document Format) JSON to plain text.

ADF is a nested tree of `node` objects. We walk it, emitting text content
and minimal structural hints (newlines, list markers, code fences).
Reference: https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/
"""

from __future__ import annotations

from typing import Any, List

_INLINE_TYPES = {"text", "hardBreak", "mention", "emoji", "inlineCard"}


def adf_to_text(node: Any) -> str:
    """Recursively render an ADF node (or tree) as plain text."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(adf_to_text(item) for item in node)
    if not isinstance(node, dict):
        return str(node)

    ntype = node.get("type", "")

    # Text leaf — honor marks (bold/italic/code/link).
    if ntype == "text":
        text = node.get("text", "")
        for mark in node.get("marks", []) or []:
            mtype = mark.get("type", "")
            if mtype == "code":
                text = f"`{text}`"
            elif mtype == "link":
                href = mark.get("attrs", {}).get("href", "")
                text = f"[{text}]({href})" if href else text
        return text

    if ntype == "hardBreak":
        return "\n"
    if ntype == "mention":
        attrs = node.get("attrs", {}) or {}
        return f"@{attrs.get('text', attrs.get('id', ''))}"
    if ntype == "emoji":
        attrs = node.get("attrs", {}) or {}
        short = attrs.get("shortName", "")
        return short or attrs.get("text", "")

    # Block containers.
    children: List[Any] = node.get("content", []) or []
    inner = "".join(adf_to_text(c) for c in children)

    if ntype in {"paragraph"}:
        return inner + "\n\n"
    if ntype in {"heading"}:
        level = int((node.get("attrs") or {}).get("level", 1))
        return f"{'#' * level} {inner}\n\n" if inner else ""
    if ntype == "bulletList":
        return "".join(_render_list_item(c, "- ") for c in children)
    if ntype == "orderedList":
        order = int((node.get("attrs") or {}).get("order", 1))
        return "".join(_render_list_item(c, f"{i}. ", start=order) for i, c in enumerate(children))
    if ntype == "listItem":
        return inner
    if ntype == "codeBlock":
        lang = (node.get("attrs") or {}).get("language", "")
        fence = f"```{lang}\n{inner}\n```\n\n" if lang else f"```\n{inner}\n```\n\n"
        return fence
    if ntype == "blockquote":
        return "\n".join(f"> {line}" for line in inner.splitlines()) + "\n\n"
    if ntype == "rule":
        return "---\n\n"
    if ntype == "table":
        return _render_table(children) + "\n"
    if ntype in {"doc"}:
        return inner.strip()
    if ntype in _INLINE_TYPES:
        return inner

    # Unknown node — keep any text inside, drop the rest.
    return inner


def _render_list_item(node: Any, prefix: str, start: int = 1) -> str:
    body = adf_to_text(node).rstrip()
    return f"{prefix}{body}\n" if body else ""


def _render_table(rows: List[Any]) -> str:
    out: List[str] = []
    for row in rows:
        if not isinstance(row, dict) or row.get("type") != "tableRow":
            continue
        cells = row.get("content", []) or []
        rendered = [adf_to_text(c).strip().replace("\n", " ") for c in cells]
        out.append("| " + " | ".join(rendered) + " |")
    return "\n".join(out)


def adf_to_markdown(value: Any) -> str:
    """Public entry: accept ADF dict, JSON string, or plain text; return text."""
    if value is None or value == "":
        return ""
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped.startswith("{"):
            return value
        import json
        try:
            value = json.loads(stripped)
        except json.JSONDecodeError:
            return value
    if isinstance(value, dict) and value.get("type") == "doc":
        return adf_to_text(value).strip()
    if isinstance(value, dict) and "content" in value:
        return adf_to_text(value).strip()
    return str(value)
