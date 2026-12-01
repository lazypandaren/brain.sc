# AGENTS.md — Knowledge Brain (Codex / multi-agent)

Keep this file short. Full protocol: `docs/PROTOCOL.md`.

## What this repo is

Cross-device knowledge vault tooling: Markdown cards + CLI `brain` + localhost neural UI.  
User data lives in a separate vault folder (often Google Drive). Config: `~/.config/brain/config.yaml`.

## Before answering from “memory”

1. Run `brain search <query>` or read vault `BRAIN.md` + `core/active.md`.
2. **Stale-guard:** if `active_stale=True` / `STALE:` / focus date **>7d** → do not trust `## Зараз`; ask focus or use last 3 scratch lines, then `brain active --focus`.
3. Open at most **1–3** cards: `brain get <slug>` (TL;DR only unless details required).
4. **Hubs ≠ degree:** prefer tag `hub` (`brain hub list` / `suggest`). Do not file by link count.
5. Do **not** scan `cards/`, `secure/`, or `_raw/` wholesale.
6. Do **not** read `secure/*.enc`. Do **not** ask for the master password — tell the user to run `brain unlock` or UI Unlock locally.
7. If root is unset: `brain init <abs-path>` / `brain set-root <abs-path>` / UI Settings.
8. `brain status`: if `ui_running=False` → tell user to start Brain (`brain ui` / Brain.app / `brain autostart on`).

## Writing back (mandatory habit)

User may forget — **you** must surface the save decision.

1. Session/ticket focus → `brain active --focus "a | b"` (rewrites `## Зараз` + date). `--set` is scratch only.
2. Mid-session scratch → `brain active --set "short scratch"`.
3. Do **not** auto-write cards/memory unless the user asked to save.
4. When wrapping useful work → **always ask** (user’s language): save to Brain? Offer draft `brain add <slug> --tldr "…" [--hub auto]` and/or `brain remember "…"`.
5. New project → `brain hub init <slug> --aliases "…"`.
6. On yes → write; then optional `brain recipe run after-session`.
7. Refresh agent snippets after protocol changes: `brain agents install`.

## Commands

```bash
brain path | status | doctor
brain search <q>
brain get <slug>
brain hub list | init <slug> --aliases "a,b" | suggest "text"
brain active --focus "…"
brain active --set "…"
brain add <slug> --tldr "..." [--hub auto]
brain remember "…"
brain ui | brain autostart on
brain upgrade --pkg …
brain agents install
brain stats
```

## Security

- Secrets only in `secure/` after unlock.
- Never commit passwords, PEM, or plaintext secrets.
- UI must stay on `127.0.0.1`.

## Docs map

| Need | File |
|------|------|
| Token protocol | `docs/PROTOCOL.md` |
| Architecture | `docs/ARCHITECTURE.md` |
| Security | `docs/SECURITY.md` |
| Model adapters | `docs/MODELS.md` |
| Claude-oriented | `CLAUDE.md` |
