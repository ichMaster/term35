# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

The device environment is partly done: see the status lines in the brief and the
Progress table in [CHANGELOG.md](docs/CHANGELOG.md). Its configuration files are in
[device/](device/). The application is at the **prototype** stage: a chat window for
the local Gemma model, without Claude. All prototype phases are written; the owner's
check on the device is left. The next stage is **OkaPi**, an agent and the main shell of
the device. It is a new application in a new package, `okapi/`. Pocket Shell stays on the
device as it is: do not change, rename or remove `pocket_shell/` or `~/pocket-shell` for OkaPi. The design documents:

- [CONCEPT_agent.md](specifications/CONCEPT_agent.md) — OkaPi: what it is, the owner's
  decisions, links to the details. Accepted on 2026-12-29. The details, each subject in one
  document only:
  - [UX.md](specifications/UX.md) — use cases, keys
  - [Design.md](specifications/Design.md) — pictures, colours, sizes, elements
  - [Architecture.md](specifications/Architecture.md) — processes, protocol, models,
    functions, approvals, monitor, storage
  - [Testing.md](specifications/Testing.md) — levels of tests, safety tests
  - [Deployment.md](specifications/Deployment.md) — versions on the device, updates, way back
  - [Roadmap.md](specifications/Roadmap.md) — phases with goals, tasks, acceptance criteria
- [VISION_pocket_shell.md](specifications/VISION_pocket_shell.md) — the prototype and the
  original plan.
- [CLAUDE_CODE_BRIEF_pocketterm35_sway.md](specifications/CLAUDE_CODE_BRIEF_pocketterm35_sway.md)
  — the device it runs on: turning a Waveshare PocketTerm35 into a Sway kiosk.

These are the specification. Read them before writing code; when a decision here
conflicts with them, they win. When they conflict with each other, the concept wins.

Where documents go:

- `specifications/` — what is to be built and why: concepts, visions, briefs, plans.
  Written before the work. The state of OkaPi's phases is kept only in `Roadmap.md`: tick a
  task when it is finished and checked.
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
  dependency must be installable from Raspberry Pi OS apt, except LiteRT-LM and the
  Claude Agent SDK, which are in folders of their own — no source builds, no
  Electron, no WebKit.
- The prototype uses the local model through LiteRT-LM, in its own process
  (`pocket_shell/gemma_worker.py`, Python of `~/llm/venv`). The window knows only the
  `Backend` class in `pocket_shell/backend.py`. GTK is used only in `app.py`,
  `chat_view.py` and `pages.py`; keep it out of the other modules, so that the tests run
  without a display.
- Conversations are JSON lines files written by `pocket_shell/store.py`. For Claude they
  will also hold the id of the session; the session itself stays in Claude Code's store.
- Claude comes with switching by hand first. Automatic routing is switched on after it has
  passed its test (phase 6 of the roadmap).
- The Claude Agent SDK runs in its own process with its own Python environment, like the
  Gemma worker. Events between window and workers contain nothing specific to one model.
- Claude's transport is the **Claude Agent SDK for Python**, one long-lived session per
  chat. Raw stream-json is never parsed directly. `can_use_tool` drives the
  permission UI; `interrupt()` drives Stop. The app never reimplements agent
  logic, permissions, or session storage — sessions live in Claude Code's own
  store under `~/.claude/projects`, so the stock CLI must be able to resume any
  session the app created, and vice versa.
- Authentication is out of scope: the user runs `claude` once in a terminal and
  the SDK reuses stored credentials. Never handle keys or tokens. The password for sudo
  goes from its dialog to sudo only, never to a model, a log or a file.
- Markdown rendering is a hand-written Markdown-to-Pango converter into a
  `GtkTextView` (no library). Completed paragraphs render; the in-flight
  paragraph shows as plain text; tables degrade to monospace.
- Pages cover the whole window; no sidebars. Only the Files page has two panels.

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
only package source (same two exceptions), never remove the stock desktop (it is the fallback), back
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

The phases are in [Roadmap.md](specifications/Roadmap.md). Phase 0, measurements on the
device, is next. Files by keys (4.1 to 4.7) and the monitor without explanations (5.1 to
5.7) do not depend on Claude and can be done any time after phase 1.

Out of scope for v1: multiple simultaneous sessions or tabs, managing MCP servers /
plugins / settings.json, anything needing a sidebar, and running on macOS or Windows.
