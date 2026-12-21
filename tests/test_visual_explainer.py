from unittest.mock import Mock

from plugins import visual_explainer


def test_render_supports_structured_explanations():
    rendered = visual_explainer.render(
        {
            "action": "show",
            "title": "Photosynthesis",
            "summary": "A concise explanation.",
            "cards": [
                {
                    "kind": "steps",
                    "title": "Process",
                    "items": [{"text": "Capture light"}, {"text": "Make sugar"}],
                },
                {"kind": "flow", "items": [{"text": "Sunlight"}, {"text": "Energy"}]},
                {
                    "kind": "table",
                    "columns": ["Input", "Output"],
                    "rows": [["Water", "Oxygen"]],
                },
                {
                    "kind": "bars",
                    "items": [{"label": "Light", "value": 4}, {"label": "Water", "value": 2}],
                },
            ],
        }
    )

    assert "# Photosynthesis" in rendered
    assert "1. Capture light" in rendered
    assert "Sunlight  →  Energy" in rendered
    assert "| Input | Output |" in rendered
    assert "Light:" in rendered


def test_render_escapes_markup_and_drops_active_links():
    rendered = visual_explainer.render(
        {
            "action": "show",
            "cards": [
                {
                    "kind": "note",
                    "body": "<script>alert(1)</script> visit https://example.com/a",
                }
            ],
        }
    )

    assert "<script>" not in rendered
    assert "https://example.com" not in rendered
    assert "link omitted" in rendered


def test_render_is_bounded_and_clear_replaces_the_board():
    long_text = "x" * 1000
    rendered = visual_explainer.render(
        {
            "action": "show",
            "summary": long_text,
            "cards": [{"kind": "steps", "items": [{"text": long_text}] * 12}] * 8,
        }
    )
    cleared = visual_explainer.render({"action": "clear", "title": "Board"})

    assert len(rendered) <= visual_explainer._MAX_OUTPUT
    assert "[Content shortened]" in rendered
    assert "cleared" in cleared


def test_run_shows_content_on_a_stable_panel_key():
    player = Mock()
    result = visual_explainer.run(
        {
            "action": "show",
            "title": "Steps",
            "cards": [{"kind": "steps", "items": [{"text": "First"}, {"text": "Then"}]}],
        },
        player=player,
    )

    assert "content panel" in result
    player.show_content.assert_called_once()
    assert player.show_content.call_args.kwargs["key"] == "visual_explainer"


def test_run_reports_unsupported_content_and_missing_panel():
    assert "No supported visual cards" in visual_explainer.run(
        {"action": "show", "cards": [{"kind": "unknown"}]}, player=Mock()
    )
    assert "unavailable" in visual_explainer.run({"action": "clear"}, player=None)
