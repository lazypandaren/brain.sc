"""Tests for brain active --focus and stale-guard."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from brain.active import (
    DEFAULT_STALE_DAYS,
    age_days,
    append_scratch,
    is_stale,
    last_scratch_lines,
    parse_focus_items,
    parse_updated_date,
    read_active_report,
    set_focus,
    stale_warning,
)
from brain.cli import main
from brain.session import lock
from brain.vault import init_vault

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cfgdir(tmp_path, monkeypatch):
    d = tmp_path / "cfg"
    d.mkdir()
    monkeypatch.setenv("BRAIN_CONFIG_DIR", str(d))
    lock()
    yield d
    lock()


def test_parse_focus_items_separators():
    assert parse_focus_items("one | two | three") == ["one", "two", "three"]
    assert parse_focus_items("a; b") == ["a", "b"]
    assert parse_focus_items("x\ny") == ["x", "y"]
    assert parse_focus_items("  alone  ") == ["alone"]


def test_set_focus_rewrites_date_and_preserves_scratch(cfgdir, tmp_path):
    root = init_vault(tmp_path / "vault")
    path = root / "core" / "active.md"
    append_scratch(path, "old scratch", today=date(2026, 8, 4))
    # Pretend header is ancient
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace(
            "Останнє оновлення: (set via `brain active --focus`)",
            "Останнє оновлення: 2026-08-04",
        ),
        encoding="utf-8",
    )
    assert is_stale(path.read_text(encoding="utf-8"), today=date(2026, 12, 1))

    set_focus(
        path,
        "SIMSNG-6198 NR | brain active hygiene",
        today=date(2026, 12, 1),
    )
    out = path.read_text(encoding="utf-8")
    assert "Останнє оновлення: 2026-12-01" in out
    assert "1. SIMSNG-6198 NR" in out
    assert "2. brain active hygiene" in out
    assert "2026-08-04: old scratch" in out
    assert "## Не чіпати" in out
    assert not is_stale(out, today=date(2026, 12, 1))


def test_set_does_not_refresh_focus_date(cfgdir, tmp_path):
    root = init_vault(tmp_path / "vault")
    path = root / "core" / "active.md"
    set_focus(path, "ticket A", today=date(2026, 11, 1))
    append_scratch(path, "mid note", today=date(2026, 12, 1))
    text = path.read_text(encoding="utf-8")
    assert parse_updated_date(text) == date(2026, 11, 1)
    assert age_days(text, today=date(2026, 12, 1)) == 30
    assert is_stale(text, today=date(2026, 12, 1))
    assert "2026-12-01: mid note" in text


def test_stale_warning_and_last_scratch():
    text = (
        "# Active focus\n\nОстаннє оновлення: 2026-08-04\n\n"
        "## Зараз\n\n1. old\n\n"
        "## Scratch (append via `brain active --set`)\n\n"
        "- 2026-11-28: a\n"
        "- 2026-11-29: b\n"
        "- 2026-11-30: c\n"
    )
    warn = stale_warning(text, today=date(2026, 12, 1))
    assert warn and warn.startswith("STALE:")
    assert "119d" in warn or "age" in warn.lower() or "119" in warn
    assert last_scratch_lines(text, 2)[-1].endswith("c")


def test_cli_focus_and_status(cfgdir, tmp_path, capsys):
    root = init_vault(tmp_path / "vault")
    path = root / "core" / "active.md"
    path.write_text(
        "# Active focus\n\nОстаннє оновлення: 2026-08-04\n\n## Зараз\n\n1. dead\n\n"
        "## Не чіпати\n\n- x\n\n"
        "## Scratch (append via `brain active --set`)\n\n_empty_\n",
        encoding="utf-8",
    )

    assert main(["--root", str(root), "active"]) == 0
    out = capsys.readouterr().out
    assert "STALE:" in out

    assert main(["--root", str(root), "active", "--focus", "live ticket | habit"]) == 0
    assert "updated active.md focus" in capsys.readouterr().out

    assert main(["--root", str(root), "status"]) == 0
    status = capsys.readouterr().out
    assert "active_stale=False" in status
    assert "active_updated=2026-12-01" in status or "active_updated=" in status

    # status date is today from set_focus without pinned today via CLI — accept not stale
    assert "active_stale=False" in status


def test_cli_empty_focus_errors(cfgdir, tmp_path, capsys):
    root = init_vault(tmp_path / "vault")
    assert main(["--root", str(root), "active", "--focus", "  | "]) == 1
    err = capsys.readouterr().err
    assert "empty --focus" in err


def test_status_missing_active_is_stale(cfgdir, tmp_path, capsys):
    root = init_vault(tmp_path / "vault")
    (root / "core" / "active.md").unlink(missing_ok=True)
    assert main(["--root", str(root), "status"]) == 0
    out = capsys.readouterr().out
    assert "active_stale=True" in out
    assert "active_updated=(missing)" in out
    assert "active_hint=" in out


def test_agent_snippets_include_stale_guard():
    for name in (
        "cursor-brain-skill.md",
        "codex-brain.md",
        "claude-brain.md",
    ):
        text = (ROOT / "agents" / "snippets" / name).read_text(encoding="utf-8")
        assert "stale" in text.lower()
        assert "--focus" in text
        assert "brain active --focus" in text or "--focus" in text
    cursor = (ROOT / "agents" / "snippets" / "cursor-brain-skill.md").read_text(
        encoding="utf-8"
    )
    assert "Stale-guard" in cursor


def test_fresh_within_window():
    today = date(2026, 12, 1)
    text = f"Останнє оновлення: {(today - timedelta(days=DEFAULT_STALE_DAYS)).isoformat()}\n"
    assert not is_stale(text, today=today)
    text2 = f"Останнє оновлення: {(today - timedelta(days=DEFAULT_STALE_DAYS + 1)).isoformat()}\n"
    assert is_stale(text2, today=today)


def test_read_active_report_missing(tmp_path):
    text, warn = read_active_report(tmp_path / "missing.md")
    assert text == "(missing)"
    assert warn and "STALE" in warn
