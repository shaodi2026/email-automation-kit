"""Mail-merge template rendering: {{var}} and {{#if field}}...{{/if}}."""
from __future__ import annotations

import re
from typing import Any, Mapping

_VAR_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_IF_OPEN_RE = re.compile(r"\{\{#if\s+([A-Za-z_][A-Za-z0-9_]*)\}\}")
_IF_CLOSE = "{{/if}}"

MISSING_POLICIES = ("error", "keep", "blank", "default")


def extract_variables(text: str) -> set[str]:
    """Return all variable and condition field names used in *text*."""
    names = set(_VAR_RE.findall(text))
    names.update(_IF_OPEN_RE.findall(text))
    return names


def _is_truthy(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() not in ("", "false", "0", "no")
    return bool(value)


def _render_ifs(text: str, context: Mapping[str, Any]) -> str:
    """Resolve {{#if}} blocks, supporting nesting by scanning."""
    while True:
        m = _IF_OPEN_RE.search(text)
        if not m:
            return text
        field = m.group(1)
        start = m.end()
        depth = 1
        pos = start
        end = -1
        while pos < len(text):
            next_open = _IF_OPEN_RE.search(text, pos)
            next_close = text.find(_IF_CLOSE, pos)
            if next_close == -1:
                raise ValueError(f"unclosed {{{{#if {field}}}}}")
            if next_open and next_open.start() < next_close:
                depth += 1
                pos = next_open.end()
            else:
                depth -= 1
                if depth == 0:
                    end = next_close
                    break
                pos = next_close + len(_IF_CLOSE)
        if end == -1:
            raise ValueError(f"unclosed {{{{#if {field}}}}}")
        inner = text[start:end]
        replacement = inner if _is_truthy(context.get(field)) else ""
        text = text[: m.start()] + replacement + text[end + len(_IF_CLOSE):]


def render_template(
    text: str,
    context: Mapping[str, Any],
    missing: str = "blank",
    defaults: Mapping[str, Any] | None = None,
) -> str:
    """Render *text* with *context*.

    Missing-variable policies:
    - ``error``: raise KeyError for the first missing variable
    - ``keep``: leave ``{{name}}`` untouched
    - ``blank``: replace with empty string (default)
    - ``default``: use ``defaults[name]`` when given, else empty string
    """
    if missing not in MISSING_POLICIES:
        raise ValueError(f"missing must be one of {MISSING_POLICIES}, got {missing!r}")
    defaults = defaults or {}
    rendered = _render_ifs(text, context)

    def _sub(m: re.Match) -> str:
        name = m.group(1)
        if name in context and context[name] is not None:
            return str(context[name])
        if missing == "error":
            raise KeyError(name)
        if missing == "keep":
            return m.group(0)
        if missing == "default":
            return str(defaults.get(name, ""))
        return ""

    return _VAR_RE.sub(_sub, rendered)


def render_many(
    text: str,
    contexts: list[Mapping[str, Any]],
    missing: str = "blank",
    defaults: Mapping[str, Any] | None = None,
) -> list[str]:
    """Render the same template for many recipients."""
    return [render_template(text, c, missing=missing, defaults=defaults) for c in contexts]
