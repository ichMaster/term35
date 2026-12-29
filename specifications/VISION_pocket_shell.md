# Vision: Pocket Shell

Working name; rename freely. Until 2026-12-29 this document was called Pocket Claude
Shell and described only a front end for Claude Code. That plan is kept in the last
section.

## Scope: the prototype comes first

Decided by the device owner on 2026-12-29. The application grows in this order:

1. **Prototype (current scope).** A chat window for the language model that already
   runs on the device, Gemma 4 E2B through LiteRT-LM. No account, no network.
   It contains: sending a message, an answer that appears as it is produced, Stop,
   formatted text, saved conversations, inserting text from a file, dictation,
   and answers read aloud.
   It does not contain: tool calls, permission prompts, diffs, the Files and
   Terminal pages. The model is too weak for multi-step work on code.
2. **Claude as a second model.** Through the Agent SDK, see "Later version with
   Claude" below. The user switches between the local model and Claude by hand.
3. **Auto-routing.** The application chooses the model for each message. Off by
   default; the user turns it on by hand. Every answer shows which model wrote it.
4. **Personal agent.** The owner will extend the application into a personal agent.
   Proposal: [CONCEPT_agent.md](CONCEPT_agent.md), a draft that waits for the owner's
   decisions. Until it is accepted, this document applies.

The window talks to a model only through a small interface (start, send, stop, new
conversation, close), so that a second model does not require changes to the window.

## One-line vision

A handheld, full-screen chat application for a Waveshare PocketTerm35 (Raspberry
Pi 5, 3.5-inch 640x480 touchscreen, 67-key QWERTY). It starts as a window for the
language model on the device and is meant to grow into a personal agent.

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

## Architecture decisions (already taken)

- Language: Python 3. UI: GTK4 + libadwaita via PyGObject, terminal via
  VTE (vte4). All available from Raspberry Pi OS apt.
- Prototype transport: LiteRT-LM in a separate process, started by the
  application with the Python of `~/llm/venv`. Commands and events are JSON lines
  over stdin and stdout. Conversations are stored by the application itself.
- Claude transport: Claude Agent SDK for Python. One long-lived session per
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

## Prototype phases

1. **[done]** Window with a plain text view: send, answer as it is produced,
   Stop, new conversation.
2. **[done]** Formatted answers: headings, lists, code, with the converter
   described above.
3. **[done]** Saved conversations and a list to return to them.
4. **[done]** Inserting text from a file into a message.
5. **[done]** Voice, added by the owner on 2026-12-29: dictation into the message, the
   answer read aloud, and the list of Bluetooth headphones from the voice demo.

All phases are checked with the real model in an invisible window. Left: the owner's
check on the device, with the touchscreen, AirPods and a human voice.

The prototype is finished when a question can be typed, answered, stopped and found
again later on the device without touching the screen, with the window under 150 MB
(the model process, up to 1.6 GB, is counted separately).

## Voice demo

**Status: works, tried with AirPods Pro 3 and a human voice.**

A separate small program, `voice_demo/`, that shows voice input and output with local
models only: Gemma turns speech into text and answers, RHVoice reads the answer aloud.
It uses the model process and the audio module of Pocket Shell, which has the same
functions since phase 5. The demo stays as the simpler program with one large button.

## Later version with Claude

The original plan, not part of the prototype.

### Original one-line vision

A handheld, full-screen front end for Claude Code that turns a Waveshare
PocketTerm35 (Raspberry Pi 5, 3.5-inch 640x480 touchscreen, 67-key QWERTY)
into a pocket coding companion: you talk to Claude, approve what it wants to
do, read its diffs, and drop into a terminal or file browser when needed,
without ever seeing a desktop.

### Why this exists

Claude Code's terminal UI is designed for a wide monitor and a mouse-free
power user. The VS Code extension has the right interaction model (a chat
column with inline tool calls and approval prompts) but needs an Electron
editor that a 4 GB Pi cannot comfortably run. Nothing in between exists.
This product takes the interaction model of the VS Code chat panel and
rebuilds it natively for a tiny landscape screen and a thumb keyboard.

### Target user

The device owner: an experienced engineer who already uses Claude Code and
wants to steer it from anywhere, review and approve changes on the go, and
occasionally poke at files or a shell. One user, one device, no multi-tenancy.

### The three pages

#### Chat (the product)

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

#### Files

A plain file browser rooted at the session's working directory: navigate,
view a file read-only with syntax highlighting, and "send to chat" (inserts
the path as an @ mention). No editing in v1.

#### Terminal

An embedded terminal (VTE) opened in the working directory, for git, tests,
and whatever the chat does not cover. Optionally a second terminal running
the stock interactive `claude` for when the wrapper is not enough.

### Non-goals for v1

Multiple simultaneous sessions or tabs; editing files; managing MCP
servers, plugins or settings.json; any feature that needs a sidebar;
running the app on macOS or Windows.

### Phases with Claude, after the prototype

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

### Success criteria

- A full Claude Code task (prompt, several tool calls with approvals,
  a diff review, final answer) can be completed on the device without
  touching the screen.
- Text is readable at arm's length; no element is ever cut off at
  640x480 with scale 1.25.
- Idle memory under 150 MB; no perceptible lag while streaming.
- Closing the app and resuming the same session from the stock CLI works.
