# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

The device environment is partly done: see the status lines in the brief and the
Progress table in [CHANGELOG.md](docs/CHANGELOG.md). Its configuration files are in
[device/](device/). The application is at the **prototype** stage: a chat window for
the local Gemma model, without Claude. All prototype phases are written; the owner's
check on the device is left. Read "Scope: the prototype comes first" in the
vision before working on it. Two design documents:

- [VISION_pocket_shell.md](specifications/VISION_pocket_shell.md) — the product:
  a native handheld front end for Claude Code.
- [CLAUDE_CODE_BRIEF_pocketterm35_sway.md](specifications/CLAUDE_CODE_BRIEF_pocketterm35_sway.md)
  — the device it runs on: turning a Waveshare PocketTerm35 into a Sway kiosk.

These two are the specification. Read both before writing code; when a decision
here conflicts with them, they win.

A third one, [CONCEPT_agent.md](specifications/CONCEPT_agent.md), is a draft of the next
stage. Do not build from it before the owner has accepted it.

Where documents go:

- `specifications/` — what is to be built and why: concepts, visions, briefs, plans.
  Written before the work; the status of each phase is kept there.
- `docs/` — what exists: the change log, keys, hardware findings, instructions.
  Written during and after the work.
- The root keeps only `README.md`, `LICENSE` and this file, because GitHub and Claude
  Code look for them there.

If you create a package, add its run, test and lint commands to this file.

This is its own **public** git repository (GitHub, MIT). Never commit
`term35-connect.txt`: it holds passwords and is listed in `.gitignore`. Keep IP
addresses, Wi-Fi names and serial numbers out of the documents. After changing a
file on the device, copy it to `device/` as well.

## Two workstreams

They are separate and independently deliverable:

1. **Device environment (the brief).** Configuring an already-running Raspberry
   Pi OS install on the device: Sway, Waybar, nwg-drawer, foot. This is system
   administration over SSH against real hardware, not code in this repo. Output
   is config files under `~/.config/{sway,waybar,nwg-drawer,foot}` on the
   device, plus `docs/CHANGELOG.md` and `README.md` here.
2. **Pocket Shell (the vision).** A Python 3 / GTK4 / libadwaita app that
   wraps the Claude Agent SDK. This is what gets built in this repo.

## Architecture decisions already taken (do not relitigate)

- Python 3, GTK4 + libadwaita via PyGObject; terminal via VTE (vte4). Every
  dependency must be installable from Raspberry Pi OS apt — no source builds, no
  Electron, no WebKit.
- The prototype uses the local model through LiteRT-LM, in its own process
  (`pocket_shell/gemma_worker.py`, Python of `~/llm/venv`). The window knows only the
  `Backend` class in `pocket_shell/backend.py`. GTK is used only in `app.py`,
  `chat_view.py` and `pages.py`; keep it out of the other modules, so that the tests run
  without a display.
- Prototype conversations are JSON lines files written by `pocket_shell/store.py`. This
  is only for the local model; conversations with Claude stay in Claude Code's store.
- Claude comes after the prototype, with manual switching between models.
  Auto-routing comes later still and is off until the user turns it on.
- Claude's transport is the **Claude Agent SDK for Python**, one long-lived session per
  chat. Raw stream-json is never parsed directly. `can_use_tool` drives the
  permission UI; `interrupt()` drives Stop. The app never reimplements agent
  logic, permissions, or session storage — sessions live in Claude Code's own
  store under `~/.claude/projects`, so the stock CLI must be able to resume any
  session the app created, and vice versa.
- Authentication is out of scope: the user runs `claude` once in a terminal and
  the SDK reuses stored credentials. Never handle keys or tokens.
- Markdown rendering is a hand-written Markdown-to-Pango converter into a
  `GtkTextView` (no library). Completed paragraphs render; the in-flight
  paragraph shows as plain text; tables degrade to monospace.
- Three full-screen pages — Chat, Files, Terminal — switched like tabs. Nothing
  ever splits the screen; no sidebars.

## The constraints that shape every UI decision

The screen is 640x480 at Sway scale 1.25–1.5, so **design for an effective width
of ~430–510 px and roughly ten visible text lines.** Consequences that are easy
to forget:

- Collapse by default. Only Claude's prose is expanded. Tool calls, thinking and
  diffs are one-line summaries until opened. Diff review is a full-screen
  overlay, never inline.
- Keyboard first, touch second: every action needs a key binding (y/n for
  permissions, Ctrl+C for Stop, Enter sends / Shift+Enter newline). Touch is a
  convenience and must never be the only way to do something.
- No emoji or icon fonts anywhere in bar or launcher text — plain text and
  system icon themes only.
- Budget: idle under 150 MB, cold start under 2 s on a Pi 5 (4 GB). Reject
  dependencies that threaten this.

For device work specifically: keep Raspberry Pi OS as the base and apt as the
only package source, never remove the stock desktop (it is the fallback), back
up every system file before editing it, record every change in `docs/CHANGELOG.md`,
and verify each step on the device before moving to the next.

## Commands

```bash
python3 -m unittest discover -s tests -t .      # tests, no display or model needed
PYTHONPATH=~/pocket-shell python3 -m pocket_shell    # run, on the device
PYTHONPATH=~/pocket-shell python3 -m bluetooth_page  # Bluetooth devices window
PYTHONPATH=~/pocket-shell python3 -m voice_demo      # voice demo, needs a microphone
```

The application is copied to `~/pocket-shell/` on the device. It needs
`gir1.2-gtk-4.0` and `gir1.2-adw-1` from apt.

## Build order

First the prototype phases listed in the vision. Then the phases with Claude, in
order: (1) transport spike — SDK session in a bare
`GtkTextView` with send/receive, y/n permission callback, Stop; (2) the Chat page
proper; (3) diff overlay and sound notification; (4) Files and Terminal pages
in-app; (5) polish and packaging. Until phase 4, Files and Terminal are stood in
for by Sway workspaces running foot and a file manager.

Out of scope for v1: multiple simultaneous sessions or tabs, editing files,
managing MCP servers / plugins / settings.json, anything needing a sidebar, and
running on macOS or Windows.
