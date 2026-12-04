"""Secure cards must never reach the synced index files in plaintext, even while unlocked."""

from __future__ import annotations

import json

from brain.cards import Card, write_card
from brain.doctor import run_doctor
from brain.index import index_path, load_index, rebuild_index, search
from brain.session import lock, unlock

PASSWORD = "s3cret-pass"
SECRET_TITLE = "Prod database root"
SECRET_TAG = "zebracred"
SECRET_TLDR = "Rotation passphrase is quartz-heron-7."


def _secure_vault(tmp_path):
    from brain.vault import init_vault

    root = init_vault(tmp_path / "vault", master_password=PASSWORD)
    write_card(
        root,
        Card(
            id="prod-db",
            title=SECRET_TITLE,
            tags=[SECRET_TAG],
            links=["how-to-use-brain"],
            secure=True,
            body=f"# TL;DR\n{SECRET_TLDR}\n",
        ),
    )
    return root


def _index_files_text(root) -> str:
    idx = root / "index"
    return "\n".join(
        (idx / name).read_text(encoding="utf-8")
        for name in ("search.json", "catalog.md", "map.md")
        if (idx / name).is_file()
    )


def test_unlocked_rebuild_writes_no_secure_plaintext(tmp_path):
    root = _secure_vault(tmp_path)
    rebuild_index(root)  # still unlocked from init
    text = _index_files_text(root)
    for secret in (SECRET_TITLE, SECRET_TAG, "quartz-heron-7"):
        assert secret not in text
    # The card is still listed, by slug, as secure.
    disk = json.loads(index_path(root).read_text(encoding="utf-8"))["cards"]
    entry = next(c for c in disk if c["id"] == "prod-db")
    assert entry["secure"] is True
    assert entry["title"] == "prod-db"
    assert entry["tags"] == [] and entry["links"] == []
    lock()


def test_unlocked_search_still_finds_secure_card_in_memory(tmp_path):
    root = _secure_vault(tmp_path)
    rebuild_index(root)
    hits = search(root, SECRET_TAG)
    assert hits and hits[0]["id"] == "prod-db"
    assert "quartz-heron-7" in hits[0]["tldr"]
    lock()
    assert search(root, SECRET_TAG) == []
    locked = next(c for c in load_index(root) if c["id"] == "prod-db")
    assert "quartz-heron-7" not in locked["tldr"]


def test_catalog_command_writes_no_secure_plaintext(tmp_path, capsys):
    """`brain catalog` rewrites index/catalog.md on its own, outside rebuild_index."""
    from brain.cli import main

    root = _secure_vault(tmp_path)  # still unlocked from init
    assert main(["--root", str(root), "catalog"]) == 0
    printed = capsys.readouterr().out
    on_disk = (root / "index" / "catalog.md").read_text(encoding="utf-8")
    for text in (printed, on_disk):
        for secret in (SECRET_TITLE, SECRET_TAG, "quartz-heron-7"):
            assert secret not in text
        assert "`prod-db`" in text
    lock()


def test_leaky_index_from_older_version_self_heals(tmp_path):
    root = _secure_vault(tmp_path)
    rebuild_index(root)
    lock()
    # Simulate search.json as written by <=0.5.0 while unlocked.
    path = index_path(root)
    data = json.loads(path.read_text(encoding="utf-8"))
    for c in data["cards"]:
        if c["id"] == "prod-db":
            c.update(title=SECRET_TITLE, tags=[SECRET_TAG], tldr=SECRET_TLDR)
    path.write_text(json.dumps(data), encoding="utf-8")

    load_index(root)
    assert SECRET_TAG not in _index_files_text(root)
    assert "quartz-heron-7" not in _index_files_text(root)


def test_doctor_clean_after_unlocked_rebuild(tmp_path):
    root = _secure_vault(tmp_path)
    rebuild_index(root)
    lock()
    unlock(root, PASSWORD)
    report = run_doctor(root)
    assert not [i for i in report.issues if "index" in i], report.issues
    lock()
