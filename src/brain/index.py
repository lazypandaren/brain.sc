"""Search index build and query."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from brain.cards import (
    SECURE_TLDR_PLACEHOLDER,
    list_card_meta,
    list_secure_meta,
    redact_secure_meta,
)
from brain.paths import atomic_write_text


def index_path(root: Path) -> Path:
    return root / "index" / "search.json"


def rebuild_index(root: Path) -> list[dict[str, Any]]:
    """Rebuild index files on disk and return the in-memory card list.

    The vault is synced (often to Google Drive), so the files written here hold
    only placeholders for secure cards, even while the vault is unlocked.
    """
    items = list_card_meta(root)
    on_disk = redact_secure_meta(items)
    payload = {"version": 1, "cards": on_disk}
    path = index_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(
        path,
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        mode=0o644,
    )
    _write_map_md(root, on_disk)
    # Lean agent catalog (token-cheap)
    from brain.recipes import write_catalog

    write_catalog(root, on_disk)
    return items


def _leaks_secure(cards: list[dict[str, Any]]) -> bool:
    """True if an index written by an older version holds decrypted secure metadata."""
    return any(
        c.get("secure")
        and (
            c.get("tldr") != SECURE_TLDR_PLACEHOLDER
            or c.get("title") != c.get("id")
            or c.get("tags")
            or c.get("links")
        )
        for c in cards
    )


def load_index(root: Path) -> list[dict[str, Any]]:
    path = index_path(root)
    if not path.is_file():
        return rebuild_index(root)
    data = json.loads(path.read_text(encoding="utf-8"))
    cards = list(data.get("cards") or [])
    if _leaks_secure(cards):
        # Self-heal indexes written before secure metadata was redacted.
        return rebuild_index(root)
    if not any(c.get("secure") for c in cards):
        return cards
    # Unlocked: restore secure metadata in memory only (placeholders when locked).
    secure = {c["id"]: c for c in list_secure_meta(root)}
    return [secure.get(c.get("id"), c) if c.get("secure") else c for c in cards]


def _tokenize(q: str) -> list[str]:
    return [t for t in re.split(r"\s+", q.strip().lower()) if t]


def search(root: Path, query: str, *, limit: int = 3) -> list[dict[str, Any]]:
    tokens = _tokenize(query)
    if not tokens:
        return []
    cards = load_index(root)
    scored: list[tuple[int, dict[str, Any]]] = []
    for c in cards:
        hay_title = (c.get("title") or "").lower()
        hay_id = (c.get("id") or "").lower()
        hay_tags = " ".join(c.get("tags") or []).lower()
        hay_tldr = (c.get("tldr") or "").lower()
        score = 0
        for t in tokens:
            if t == hay_id or t == hay_title:
                score += 100
            elif t in hay_id or t in hay_title:
                score += 50
            if t in hay_tags:
                score += 30
            if t in hay_tldr:
                score += 10
        if score:
            scored.append((score, c))
    scored.sort(key=lambda x: (-x[0], x[1].get("id") or ""))
    return [c for _, c in scored[:limit]]


def _write_map_md(root: Path, items: list[dict[str, Any]]) -> None:
    lines = ["# Knowledge map", "", "| id | title | tags |", "|----|-------|------|"]
    for c in items:
        tags = ", ".join(c.get("tags") or [])
        sec = " 🔒" if c.get("secure") else ""
        lines.append(f"| `{c.get('id')}` | {c.get('title')}{sec} | {tags} |")
    lines.append("")
    (root / "index" / "map.md").write_text("\n".join(lines), encoding="utf-8")
