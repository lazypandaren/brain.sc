"""core/active.md helpers: focus rewrite, scratch append, stale guard."""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

DEFAULT_STALE_DAYS = 7

_DATE_RE = re.compile(
    r"Останнє оновлення:\s*(\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)

_DEFAULT_DONT_TOUCH = (
    "## Не чіпати\n\n"
    "- `_raw/`\n"
    "- `secure/` без локального unlock\n"
    "- vault plaintext secrets / PEM\n"
)

_SCRATCH_HEADING = "## Scratch (append via `brain active --set`)"


def active_path(root: Path) -> Path:
    return root / "core" / "active.md"


def parse_focus_items(raw: str) -> list[str]:
    """Split focus text into 1–N short bullets."""
    text = (raw or "").strip()
    if not text:
        return []
    if "\n" in text:
        parts = text.splitlines()
    elif "|" in text:
        parts = text.split("|")
    elif ";" in text:
        parts = text.split(";")
    else:
        parts = [text]
    return [p.strip(" -\t") for p in parts if p.strip(" -\t")]


def parse_updated_date(text: str) -> date | None:
    m = _DATE_RE.search(text or "")
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%Y-%m-%d").date()
    except ValueError:
        return None


def age_days(text: str, *, today: date | None = None) -> int | None:
    updated = parse_updated_date(text)
    if updated is None:
        return None
    return (today or date.today()).toordinal() - updated.toordinal()


def is_stale(
    text: str,
    *,
    max_days: int = DEFAULT_STALE_DAYS,
    today: date | None = None,
) -> bool:
    age = age_days(text, today=today)
    if age is None:
        return True
    return age > max_days


def last_scratch_lines(text: str, n: int = 3) -> list[str]:
    lines = []
    for line in (text or "").splitlines():
        s = line.strip()
        if re.match(r"^-\s+\d{4}-\d{2}-\d{2}:\s+", s):
            lines.append(s[2:].strip() if s.startswith("- ") else s)
    return lines[-n:]


def stale_warning(
    text: str,
    *,
    max_days: int = DEFAULT_STALE_DAYS,
    today: date | None = None,
) -> str | None:
    age = age_days(text, today=today)
    if age is None:
        return (
            f"STALE: no focus date in active.md (max {max_days}d). "
            "Do not trust ## Зараз. Ask user or use last scratch lines. "
            'Fix: brain active --focus "…"'
        )
    if age > max_days:
        scratch = last_scratch_lines(text, 3)
        hint = "; ".join(scratch) if scratch else "(no dated scratch)"
        return (
            f"STALE: focus header is {age}d old (max {max_days}d). "
            "Do not trust ## Зараз. "
            f"Recent scratch: {hint}. "
            'Fix: brain active --focus "…"'
        )
    return None


def _section_body(text: str, heading: str) -> str | None:
    """Return body after heading until next ## or end; None if missing."""
    pattern = re.compile(
        rf"^{re.escape(heading)}\s*\n(.*?)(?=^##\s|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    m = pattern.search(text)
    if not m:
        return None
    return m.group(1).rstrip()


def _replace_or_insert_section(text: str, heading: str, body: str) -> str:
    body = body.rstrip() + "\n"
    pattern = re.compile(
        rf"^{re.escape(heading)}\s*\n.*?(?=^##\s|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    block = f"{heading}\n\n{body}"
    if pattern.search(text):
        return pattern.sub(block, text, count=1)
    # Insert before next major section if possible, else append
    return text.rstrip() + "\n\n" + block


def set_focus(
    path: Path,
    items: list[str] | str,
    *,
    today: date | None = None,
) -> str:
    """Rewrite ## Зараз + header date; preserve Не чіпати and Scratch."""
    if isinstance(items, str):
        items = parse_focus_items(items)
    items = [i for i in items if i]
    if not items:
        raise ValueError("focus requires at least one item")

    today = today or date.today()
    text = path.read_text(encoding="utf-8") if path.is_file() else "# Active focus\n"

    dont = _section_body(text, "## Не чіпати")
    scratch = _section_body(text, _SCRATCH_HEADING)
    # Also accept older "## Scratch" heading without the hint
    if scratch is None:
        scratch = _section_body(text, "## Scratch")

    focus_lines = "\n".join(f"{i}. {item}" for i, item in enumerate(items, 1))
    dont_block = (
        f"## Не чіпати\n\n{dont.strip()}\n"
        if dont is not None
        else _DEFAULT_DONT_TOUCH
    )
    scratch_body = scratch.strip() if scratch is not None else ""
    scratch_block = f"{_SCRATCH_HEADING}\n\n"
    if scratch_body:
        scratch_block += scratch_body + "\n"
    else:
        scratch_block += "_empty_\n"

    new_text = (
        f"# Active focus\n\n"
        f"Останнє оновлення: {today.isoformat()}\n\n"
        f"## Зараз\n\n"
        f"{focus_lines}\n\n"
        f"{dont_block.rstrip()}\n\n"
        f"{scratch_block.rstrip()}\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new_text, encoding="utf-8")
    return new_text


def append_scratch(path: Path, line: str, *, today: date | None = None) -> str:
    """Append a dated scratch bullet (does not refresh focus date)."""
    today = today or date.today()
    bullet = f"- {today.isoformat()}: {line.strip()}\n"
    text = path.read_text(encoding="utf-8") if path.is_file() else "# Active focus\n"

    if _SCRATCH_HEADING in text or re.search(r"^## Scratch\b", text, re.MULTILINE):
        # Append at end of scratch section
        heading = _SCRATCH_HEADING if _SCRATCH_HEADING in text else "## Scratch"
        body = _section_body(text, heading) or ""
        body = body.replace("_empty_", "").rstrip()
        new_body = (body + "\n" if body else "") + bullet.rstrip()
        text = _replace_or_insert_section(text, _SCRATCH_HEADING, new_body)
        # If old heading was ## Scratch, normalize by rewrite via replace on old too
        if heading == "## Scratch" and _SCRATCH_HEADING not in text:
            text = re.sub(
                r"^## Scratch\b",
                _SCRATCH_HEADING,
                text,
                count=1,
                flags=re.MULTILINE,
            )
    else:
        if not text.endswith("\n"):
            text += "\n"
        text += f"\n{_SCRATCH_HEADING}\n\n{bullet}"

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text


def read_active_report(
    path: Path,
    *,
    max_days: int = DEFAULT_STALE_DAYS,
    today: date | None = None,
) -> tuple[str, str | None]:
    """Return (file text, optional STALE warning)."""
    if not path.is_file():
        return "(missing)", (
            f"STALE: active.md missing. Fix: brain active --focus \"…\" "
            f"(max {max_days}d)"
        )
    text = path.read_text(encoding="utf-8")
    return text, stale_warning(text, max_days=max_days, today=today)
