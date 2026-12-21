"""Render model-authored explanations as safe, structured content panels."""

from __future__ import annotations

import math
import re
from typing import Any

_MAX_CARDS = 8
_MAX_ITEMS = 12
_MAX_TEXT = 240
_MAX_OUTPUT = 3_800
_KINDS = {"note", "steps", "flow", "timeline", "table", "bars", "formula"}
_URL = re.compile(r"https?://\S+", re.IGNORECASE)

PLUGIN = {
    "name": "visual_explainer",
    "tier": "core",
    "brief": (
        "Shows a structured visual explanation, walkthrough, flow, timeline, "
        "table, or chart."
    ),
    "description": (
        "Shows a structured explanation in JARVIS's content panel. Use for "
        "conceptual explanations, step-by-step walkthroughs, timelines, simple "
        "flows, tables, and comparisons when a visual layout will help. Write "
        "all text in the user's language. For screen tasks that need clicks use "
        "screen_agent; for wiring or assembly use build_guide; for quizzes use "
        "quiz. Use action='clear' when the user asks to remove this explanation."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "enum": ["show", "clear"],
                "description": (
                    "'show' renders cards; 'clear' replaces this board with a "
                    "cleared state."
                ),
            },
            "title": {
                "type": "STRING",
                "description": "Short title, in the user's language.",
            },
            "summary": {
                "type": "STRING",
                "description": "One brief summary of the explanation.",
            },
            "cards": {
                "type": "ARRAY",
                "description": "Up to eight structured cards, in display order.",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "kind": {
                            "type": "STRING",
                            "enum": sorted(_KINDS),
                            "description": "note, steps, flow, timeline, table, bars, or formula.",
                        },
                        "title": {"type": "STRING"},
                        "body": {"type": "STRING"},
                        "items": {
                            "type": "ARRAY",
                            "description": "Text steps/nodes, timeline entries, or chart entries.",
                            "items": {
                                "type": "OBJECT",
                                "properties": {
                                    "text": {"type": "STRING"},
                                    "date": {"type": "STRING"},
                                    "label": {"type": "STRING"},
                                    "detail": {"type": "STRING"},
                                    "value": {"type": "NUMBER"},
                                },
                            },
                        },
                        "columns": {"type": "ARRAY", "items": {"type": "STRING"}},
                        "rows": {
                            "type": "ARRAY",
                            "items": {
                                "type": "ARRAY",
                                "items": {"type": "STRING"},
                            },
                        },
                    },
                    "required": ["kind"],
                },
            },
        },
        "required": ["action"],
    },
}


def _text(value: Any, limit: int = _MAX_TEXT) -> str:
    if not isinstance(value, (str, int, float)):
        return ""
    text = _URL.sub("[link omitted]", str(value))
    text = "".join(ch for ch in text if ch.isprintable() or ch in "\t\n")
    text = " ".join(text.split())
    return text[:limit]


def _md(value: Any, limit: int = _MAX_TEXT) -> str:
    text = _text(value, limit)
    for char in "\\`*_{}[]<>#+-.!|":
        text = text.replace(char, "\\" + char)
    return text


def _items(card: dict) -> list:
    items = card.get("items")
    return items[:_MAX_ITEMS] if isinstance(items, list) else []


def _render_card(card: Any, index: int) -> str:
    if not isinstance(card, dict) or card.get("kind") not in _KINDS:
        return ""
    kind = card["kind"]
    title = _md(card.get("title") or kind.title(), 100)
    lines = [f"### {index}. {title}"]
    body = _md(card.get("body"))

    if kind in {"note", "formula"}:
        if body:
            lines.extend(["", body])
        return "\n".join(lines)
    if kind == "steps":
        for item in _items(card):
            text = _md(item.get("text") if isinstance(item, dict) else item)
            if text:
                lines.append(f"{len(lines)}. {text}")
        return "\n".join(lines)
    if kind == "flow":
        nodes = [
            _md(item.get("text") if isinstance(item, dict) else item)
            for item in _items(card)
        ]
        nodes = [node for node in nodes if node]
        if nodes:
            lines.extend(["", "  →  ".join(nodes)])
        return "\n".join(lines)
    if kind == "timeline":
        for item in _items(card):
            if not isinstance(item, dict):
                continue
            date = _md(item.get("date"), 40)
            label = _md(item.get("label") or item.get("text"), 100)
            detail = _md(item.get("detail"), 160)
            if date or label:
                lines.append(f"- **{date}** {label}" + (f": {detail}" if detail else ""))
        return "\n".join(lines)
    if kind == "table":
        columns = card.get("columns")
        rows = card.get("rows")
        if not isinstance(columns, list) or not isinstance(rows, list) or not columns:
            return ""
        columns = [_md(col, 80) for col in columns[:6]]
        lines.extend(
            [
                "",
                "| " + " | ".join(columns) + " |",
                "| " + " | ".join("---" for _ in columns) + " |",
            ]
        )
        for row in rows[:_MAX_ITEMS]:
            if isinstance(row, dict):
                cells = [_md(row.get(str(col), ""), 100) for col in card["columns"][:6]]
            elif isinstance(row, list):
                cells = [_md(cell, 100) for cell in row[:6]]
            else:
                continue
            cells = (cells + [""] * len(columns))[: len(columns)]
            lines.append("| " + " | ".join(cells) + " |")
        return "\n".join(lines)
    if kind == "bars":
        values = []
        for item in _items(card):
            if not isinstance(item, dict):
                continue
            try:
                value = float(item.get("value"))
            except (TypeError, ValueError):
                continue
            if not math.isfinite(value) or value < 0:
                continue
            values.append((_md(item.get("label"), 80), value))
        maximum = max((value for _, value in values), default=0.0)
        for label, value in values:
            width = round(20 * value / maximum) if maximum else 0
            lines.append(f"- {label}: `{'#' * width}{' ' * (20 - width)}` {value:g}")
        return "\n".join(lines)
    return ""


def render(parameters: dict) -> str:
    """Build bounded Markdown from a model tool call without accepting markup."""
    title = (
        _md(parameters.get("title") or "Visual explanation", 80)
        or "Visual explanation"
    )
    if parameters.get("action") == "clear":
        return f"# {title}\n\nThe visual explanation has been cleared."

    summary = _md(parameters.get("summary"), 600)
    cards = parameters.get("cards")
    if not isinstance(cards, list):
        cards = []
    parts = [f"# {title}"]
    if summary:
        parts.extend(["", summary])
    for index, card in enumerate(cards[:_MAX_CARDS], 1):
        rendered = _render_card(card, index)
        if rendered:
            parts.extend(["", rendered])
    output = "\n".join(parts)
    if len(output) > _MAX_OUTPUT:
        suffix = "\n\n[Content shortened]"
        output = output[: _MAX_OUTPUT - len(suffix)].rstrip() + suffix
    return output


def run(parameters: dict, player=None, session_memory=None) -> str:
    if not callable(getattr(player, "show_content", None)):
        return "The visual explanation panel is unavailable."
    action = parameters.get("action")
    if action not in {"show", "clear"}:
        return "Choose whether to show or clear the visual explanation."
    cards = parameters.get("cards")
    if not isinstance(cards, list):
        cards = []
    if action == "show" and not any(
        _render_card(card, index)
        for index, card in enumerate(cards[:_MAX_CARDS], 1)
    ):
        return (
            "No supported visual cards were provided; add a note, steps, flow, "
            "timeline, table, bars, or formula."
        )
    content = render(parameters)
    try:
        player.show_content(
            _text(parameters.get("title") or "Visual explanation", 48) or "Visual explanation",
            content,
            key="visual_explainer",
        )
    except Exception as exc:
        return f"The visual explanation could not be shown: {type(exc).__name__}."
    return "The visual explanation is on the JARVIS content panel."
