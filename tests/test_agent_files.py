from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_both_agents_get_the_same_rules():
    assert (ROOT / "CLAUDE.md").read_text("utf-8") == (ROOT / "AGENTS.md").read_text("utf-8")
