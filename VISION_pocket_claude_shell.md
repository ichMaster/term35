# Vision: Pocket Claude Shell

Working name; rename freely.

## One-line vision

A handheld, full-screen front end for Claude Code that turns a Waveshare
PocketTerm35 (Raspberry Pi 5, 3.5-inch 640x480 touchscreen, 67-key QWERTY)
into a pocket coding companion: you talk to Claude, approve what it wants to
do, read its diffs, and drop into a terminal or file browser when needed,
without ever seeing a desktop.

## Why this exists

Claude Code's terminal UI is designed for a wide monitor and a mouse-free
power user. The VS Code extension has the right interaction model (a chat
column with inline tool calls and approval prompts) but needs an Electron
editor that a 4 GB Pi cannot comfortably run. Nothing in between exists.
This product takes the interaction model of the VS Code chat panel and
rebuilds it natively for a tiny landscape screen and a thumb keyboard.

## Target user

The device owner: an experienced engineer who already uses Claude Code and
wants to steer it from anywhere, review and approve changes on the go, and
occasionally poke at files or a shell. One user, one device, no multi-tenancy.

## Product principles

1. One thing on screen at a time. Three full-screen pages (Chat, Files,
   Terminal) switched like tabs. Nothing ever splits the screen.
2. Keyboard first, touch second. Every action has a key; touch is a
   convenience, never a requirement.
3. Collapse by default. On roughly ten visible lines, only Claude's prose
   is expanded. Tool calls, thinking, and diffs are one-line summaries
   until opened.
4. Thin transport, no reimplementation. The app drives the official
   Claude Code via the Agent SDK. It never reimplements agent logic,
   permissions, or session storage.
5. Native and light. No Electron, no WebKit. Must idle under 150 MB and
   start in under two seconds on a Pi 5.
6. Reversible. Runs as a normal Wayland window under Sway; killing it
   loses nothing, because sessions live in Claude Code's own store.

## The three pages

### Chat (the product)

Modelled on the VS Code extension's chat panel, compressed for 640x480:

- Header (one line): project folder name, model, permission mode,
  context-usage indicator, activity spinner.
- Stream: Claude's messages rendered as Markdown; user messages
  right-aligned or prefixed; tool calls as single collapsible rows
  ("Edit src/main.py", "Bash: pytest"); thinking as a collapsed row.
- Permission prompt appears inline in the stream with two large buttons
  (Allow / Deny) and an "Always allow for this session" option; keys y / n.
- Diff review opens as a full-screen overlay with scroll and the same
  Allow / Deny controls at the bottom.
- Input (bottom): multi-line entry; Enter sends, Shift+Enter newlines;
  slash-command autocomplete; @ inserts a file path from the Files page.
- Stop (Ctrl+C) interrupts the current turn without losing context.
- Session picker: start in a folder, or resume any session from
  ~/.claude/projects.

### Files

A plain file browser rooted at the session's working directory: navigate,
view a file read-only with syntax highlighting, and "send to chat" (inserts
the path as an @ mention). No editing in v1.

### Terminal

An embedded terminal (VTE) opened in the working directory, for git, tests,
and whatever the chat does not cover. Optionally a second terminal running
the stock interactive `claude` for when the wrapper is not enough.

## Architecture decisions (already taken)

- Language: Python 3. UI: GTK4 + libadwaita via PyGObject, terminal via
  VTE (vte4). All available from Raspberry Pi OS apt.
- Transport: Claude Agent SDK for Python. One long-lived session per
  chat; `can_use_tool` callback drives the permission UI; `interrupt()`
  drives Stop. Raw stream-json is not used directly.
- Markdown: own Markdown-to-Pango converter into a GtkTextView. Render
  completed paragraphs; show the in-flight paragraph as plain text.
  Tables degrade to monospace text.
- Display: Sway output scale 1.25 to 1.5; layout must work at an effective
  width of about 430 to 510 px.
- Authentication: user runs `claude` once in the terminal; the SDK reuses
  stored credentials. The app never handles keys or tokens.
- Notifications: short sound through the device speaker when a permission
  prompt is waiting; hook point reserved for an external companion device.
- Packaging: single Python package, launched as a Sway window bound to a
  key; no daemon, no root.

## Non-goals for v1

Multiple simultaneous sessions or tabs; editing files; managing MCP
servers, plugins or settings.json; any feature that needs a sidebar;
running the app on macOS or Windows.

## Phases

1. **[not started]** Transport spike: SDK session in a bare GtkTextView, send / receive,
   permission callback with y / n, Stop. Success = a real edit approved
   from the device.
2. **[not started]** Chat page proper: Markdown rendering, collapsible tool rows, header,
   input with slash and @ support, session picker.
3. **[not started]** Diff overlay and sound notification.
4. **[not started]** Files and Terminal pages inside the app (until then, Sway workspaces
   with foot and a file manager stand in).
5. **[not started]** Polish: font scale setting, context-usage indicator, crash and
   network-loss recovery, packaging.

## Success criteria

- A full Claude Code task (prompt, several tool calls with approvals,
  a diff review, final answer) can be completed on the device without
  touching the screen.
- Text is readable at arm's length; no element is ever cut off at
  640x480 with scale 1.25.
- Idle memory under 150 MB; no perceptible lag while streaming.
- Closing the app and resuming the same session from the stock CLI works.
