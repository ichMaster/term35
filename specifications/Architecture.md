# Architecture of OkaPi

**Status:** draft of 2026-12-30, written from the accepted
[concept](CONCEPT_agent.md). Nothing described as new is built yet. What the owner does with
the program is in [UX.md](UX.md), how it looks in [Design.md](Design.md), the order of the
work in [Roadmap.md](Roadmap.md).

## 1. Processes

Every part is a separate process, so that one can fail or be restarted without the others.

```mermaid
flowchart LR
  Owner((Owner)) -->|keys, touch, voice| Window
  Window[Window<br>GTK 4] <-->|JSON lines| Gemma[Gemma worker<br>LiteRT-LM]
  Window <-->|JSON lines| Claude[Claude worker<br>Claude Agent SDK]
  Claude <-->|internet| Anthropic[(Anthropic)]
  Window --> Device[Device functions<br>programs, files, sound, system]
  Claude --> Bash[bash, files, git]
  Monitor[Monitor<br>user service] -->|alert files| Window
  Monitor -->|popup| Mako[mako]
```

| Process | Work | Python | State today |
|---|---|---|---|
| **Window** | everything on the screen, choice of the model, approvals, log, device functions | system | exists as Pocket Shell, 42 MB |
| **Gemma worker** | simple answers, one device function per request, speech to text | `~/llm/venv` | exists, up to 1.6 GB |
| **Claude worker** | tasks with many steps | `~/claude-sdk/venv` | new |
| **Monitor** | reads system values, raises alerts; no GTK, no model | system | new |

The Claude worker starts Claude Code, which is part of the SDK package, as its own child
process. The Gemma worker starts with the window, as today, and the Claude worker with the
first request that needs it. Both end with the window.

## 2. Modules

OkaPi is a new package, `okapi`, beside `pocket_shell`. It gets copies of the modules named
under "Origin" and does not import anything from `pocket_shell`, so that work on OkaPi cannot
change the prototype. GTK is used only in `app.py` and `ui/`, so that
everything else can be tested without a display.

| Module | Work | Origin |
|---|---|---|
| `app.py`, `ui/` | window, one file per page, common widgets | `app.py`, `chat_view.py`, `pages.py` |
| `backend.py` | starts a worker, sends commands, delivers events | as today, new events |
| `workers/gemma.py` | Gemma worker | `gemma_worker.py` |
| `workers/claude.py` | Claude worker | new |
| `router.py` | decides which model answers | new |
| `rules.py` | assigns a class to a command or function | new |
| `approvals.py` | what is allowed at the moment, for how long | new |
| `actions.py` | log of actions, copies of files, undo | new |
| `functions/` | device functions: `programs`, `state`, `sound`, `files`, `packages`, `system`, `screen` | new, `files.py` |
| `askpass.py` | small program that sudo starts to get the password | new |
| `monitor/` | checks, alerts, service | new |
| `store.py`, `markdown.py`, `dictation.py`, `audio.py`, `keys.py` | conversations and settings, formatted text, voice, list of keys | as today |

`bluetooth_page` stays a separate package; its BlueZ module is used by Settings.

## 3. Protocol between window and workers

One JSON object per line: commands go to the standard input of the worker, events come
from its standard output. **Nothing in it is specific to one model**, so that another
worker can be added without changing the window.

| Command | Data | |
|---|---|---|
| `send` | text | exists |
| `stop` | | exists |
| `new` | history | exists |
| `transcribe` | path, language | exists, Gemma only |
| `decide` | id, allow, message | answer to `ask` |
| `result` | id, ok, text | answer to `call` |
| `model` | name | another model of the same provider |
| `resume` | session | continue an earlier session |

| Event | Data | |
|---|---|---|
| `ready`, `text`, `done`, `forgot`, `transcript`, `closed` | as described in `backend.py` | exist |
| `error` | message, too_long, **kind**: `network`, `sign_in`, `limit`, `other` | extended |
| `step` | id, title, detail, state: `running`, `done`, `failed` | a function runs or has ended |
| `ask` | id, class, title, command, change (old and new text) | an approval is needed |
| `call` | id, function, arguments | the window must run a device function |
| `cost` | amount, share of the limit if known | after each answer |
| `session` | id | stored with the conversation |
| `hand_over` | reason | Gemma asks for Claude |

**Why `call` exists.** The device functions run in one place, the window process, in a
thread of their own. Keys, Gemma and Claude all use them, so an operation behaves the same
whoever started it, passes the same approval and appears in the same log.

### Example: Claude changes a file

1. The owner sends a request. `router.py` chooses Claude; the window sends `send`.
2. Claude reads the file. The worker assigns the class Read and reports `step`.
3. Claude wants to edit the file. The class is Change, so the worker sends `ask` with the
   old and the new text and waits.
4. `approvals.py` finds no valid permission. The window shows the card.
5. The owner presses `Y`. `actions.py` saves a copy of the file, then the window sends
   `decide`.
6. The worker lets the SDK do the edit and reports `step` with `done`. The window writes
   the log entry.
7. `text` and `done` arrive with the answer.

## 4. Which model answers

### What each model can do here

| | Gemma 4 E2B on the device | Claude |
|---|---|---|
| Works without network | yes | no |
| Speed | reads about 100 tokens/s, writes about 8.5 tokens/s (measured) | depends on the network |
| Space for a conversation | 4096 tokens (as configured) | up to 1,000,000 tokens |
| Work in several steps | not planned | yes |
| Cost | none | plan limits, or price per token |

LiteRT-LM supports [functions that Gemma 4 can call](https://developers.google.com/edge/litert-lm/python).
There is no published score for the E2B size. In
[one independent test](https://dev.to/vystartasv/google-said-it-had-native-function-calling-i-tested-it-54i7)
the larger E4B passed two of six agent scenarios and could not chain two calls. Gemma
therefore gets only about ten functions and may call one per request.

### Order of the rules

The first rule that applies decides:

1. **The owner's choice:** the mode Local or Claude, `Ctrl+Enter`, or "Клод, …" or
   "Claude, …" at the beginning of a message.
2. **A task that is running.** Replies such as "yes, do it" stay with the model that asked.
3. **No network or not signed in:** Gemma, with a note if the task needs Claude.
4. **Fixed rules:** the internet, git, program code, installing, configuration, pictures,
   several steps, or a text too long for Gemma go to Claude.
5. **Gemma decides** about the rest: it answers, calls one function, or calls
   `ask_claude`. An invalid or failed call also goes to Claude.

Rules 4 and 5 are the mode Auto. It is switched on in phase 6, after its test.

**Claude model:** Opus 5.6 by default, Sonnet 5.6 or Haiku 5.5 as a setting.

### Changing the model within a conversation

Claude receives the earlier messages as text. Gemma receives only questions and final
answers, the latest that fit. The conversation file stores all messages and the id of the
Claude session. The session itself stays in Claude Code's folder `~/.claude/projects`, so
that `claude --resume` can open it. That this works in both directions is checked in
phase 0.

## 5. Functions

| Group | Examples | Gemma | Claude |
|---|---|---|---|
| Programs | list, open, switch to, close | yes | yes |
| State | temperature, memory, disk, network, alerts | yes | yes |
| Sound | connect headphones, choose the voice, read aloud on or off | yes | yes |
| Files | everything in Files | simple ones | yes |
| Bash | any command | no | yes |
| Packages | find, install, remove, update with apt | no | yes |
| System | services, logs, Wi-Fi, configuration files, power | no | yes |
| Internet | search, read a page, download | no | yes |
| Git and GitHub | clone, commit, branch, push, pull request | no | yes |
| Screen | take a picture of the screen and look at it | no | yes |

Bash, reading and editing files, web search and web pages come with the SDK. Git is used
through bash. The other groups are our own functions; the Claude worker offers them to the
SDK as in-process tools that only send `call` and wait for `result`.

Each function has one definition: name, description, parameters, class, the Python function,
and how to undo it if that is possible. The lists for both models, the entries in Actions
and the tests are made from these definitions.

First list for Gemma: `open_program`, `close_program`, `device_state`, `alerts`,
`headphones`, `voice`, `open_folder`, `mark_files`, `plan_files` (copy, move or delete the
marked files), and `ask_claude`.

A line that begins with `!` runs directly in bash, without any model and without a
question, because the owner typed it.

## 6. Approvals and safety

"Access to everything" means that nothing is out of reach, not that everything happens
without a question.

| Class | Examples | What happens |
|---|---|---|
| **Read** | read a file, `git status`, web search, open a program | runs at once, shown as one line |
| **Change** | edit a file at home, commit, download, move to the trash | asks; `A` allows this kind until the end of the conversation |
| **System** | sudo, apt, `/etc`, services, final deletion, `git push`, restart, sending a file out | asks every time and shows the exact command |
| **Owner only** | formatting a disk, removing the stock desktop or SSH, the keyboard firmware, OkaPi's own approval rules | OkaPi does not run it, but shows the command for the terminal |

Rules:

1. A command that cannot be classified counts as System.
2. After something was read from the internet in a task, `A` is not in force until the task
   ends. A page can contain text that tries to give the model orders.
3. An approval takes `Y` or `N` only if the message field was empty when it appeared.
   Otherwise a letter typed at that moment could approve it. `Ctrl+Y` always works.
4. Before a system file is changed, a copy is saved. Every action is logged: time, model,
   command, class, approval, result, and how to undo it if that is known.
5. The models may not read files with keys and passwords: `~/.ssh`, the sign-in files of
   Claude and GitHub, the browser profile.
6. `Ctrl+C` stops the task. Commands already completed stay in the log.

### How a shell command gets its class

`rules.py` splits a line into simple commands at `;`, `&&`, `||`, `|` and line ends and
looks up each one in a table of known programs and options. The highest class counts.
Writing into a file with `>` is Change at home and System elsewhere. A command with
`$(…)`, backquotes, `eval`, `xargs`, a variable as the program name, or a program that is
not in the table is System.

### Two checks in the SDK

1. A **hook before every call** assigns the class, adds the call to the log and refuses
   "Owner only" and the files of rule 5. A refusal by a hook
   [applies in every permission mode](https://code.claude.com/docs/en/agent-sdk/permissions).
2. For Change and System the hook answers "ask", and the callback **`can_use_tool`** sends
   `ask` to the window. It waits without a time limit.

The documentation does not say whether "ask" from a hook also brings those calls to the
callback that would otherwise run without a question, such as read-only bash commands. Phase
0 tests it. If it does not, the hook itself waits for the owner's decision.

The worker is started with `setting_sources=[]`. Otherwise a rule in the settings file of
Claude Code could allow a command that OkaPi would ask about. The SDK's own way to remember
approvals is not used; only `approvals.py` does that.

### The password for sudo

1. A command with sudo is approved as System. Then the window opens a permission for this
   one command.
2. sudo starts `askpass.py`, which connects to a socket of the window in
   `$XDG_RUNTIME_DIR/okapi/`. The window accepts it only during an approved command and
   only if the process descends from the worker, or from the window for a `!` command.
3. If no password is stored, the dialog appears. The password goes to sudo and stays in the
   memory of the window for at most 15 minutes. It is never written to a file, a log or a
   message for a model.
4. The present exception that lets apt and dpkg run without a password is removed in phase
   3, because a package can run any command as root.

### Limits of this protection

1. An approved script can do anything the user account can do, including reading the files
   of rule 5.
2. A harmful program that already runs as the same user could read the memory of the window.
3. The SDK has a sandbox for bash, but its
   [documentation](https://code.claude.com/docs/en/sandboxing) says it is not a security
   boundary, so OkaPi does not rely on it.
4. Whatever Claude reads is sent to Anthropic. In the mode Local nothing is sent.

## 7. Monitor

The monitor compares values with fixed limits. No model runs for this: Gemma uses all four
processor cores while it answers, and asking Claude every minute would cost money.

| Watched | Source | Warning | Alarm |
|---|---|---|---|
| Processor temperature | kernel | 80 °C for a minute | 85 °C |
| Supply voltage | `vcgencmd get_throttled` | too low once | repeatedly |
| Disk space | file system | under 1 GB | under 300 MB |
| SD card | kernel log | | read or write error, card became read-only |
| Memory | kernel | under 400 MB free | a program was ended for lack of memory |
| Services | systemd | a service failed | SSH or the network service failed |
| Programs | system log | a program crashed | |
| Network | NetworkManager | no connection for 2 minutes | |
| Security | system log | wrong passwords, new open port, new autostart entry | SSH login from an unknown address |
| Updates | apt, once a day | security updates available | |
| Headphones | BlueZ | battery under 15% | |
| OkaPi itself | window | an approval is waiting, the Claude limit is reached | |

The limits are starting values, kept in the settings file. **The battery of the device
cannot be watched**, because the hardware does not report its level
([README](../README.md#battery)).

1. Values are read every 10 seconds; log lines arrive through `journalctl --follow`.
2. An alert is reported once and stays in the list until the cause is gone. It is reported
   again only if it returns. To end an alert, the value must be better than the limit by a
   margin, so that a value near the limit does not produce a series of alerts.
3. The monitor writes `alerts.jsonl` and `state.json`. The window watches these files; the
   bar at the bottom reads the number of alerts from them.
4. Popups go through `mako`, a notification program for Sway from apt.
5. It runs as a service of the user, also when the window is closed. Target: under 25 MB
   and under 1% of one processor core.
6. It repairs nothing. Explain sends the alert, the measured values and related log lines
   to a model; a repair that the model proposes needs approval as usual.

## 8. Files on the device

| Path | Contents | Written by |
|---|---|---|
| `~/.config/okapi/settings.json` | settings, limits, muted alerts | window |
| `~/.local/share/okapi/conversations/` | conversations, one JSON lines file each | window |
| `~/.local/state/okapi/actions.jsonl` | log of actions | window |
| `~/.local/state/okapi/backup/` | copies of changed files with date and original path | window |
| `~/.local/state/okapi/alerts.jsonl`, `state.json` | alerts, current values | monitor |
| `~/.local/state/okapi/*.log` | technical messages of the four processes | each process |
| `~/.claude/projects/` | Claude sessions | Claude Code |
| `$XDG_RUNTIME_DIR/okapi/` | socket for the password | window |

The folders have rights 700. Copies are kept for 90 days or up to 200 MB, technical logs up
to 5 MB. In phase 1 the conversations of Pocket Shell are copied once; after that each program
has its own. Nothing of OkaPi writes into the folders of Pocket Shell.

## 9. Place in Sway

1. OkaPi has workspace 1 for itself. Programs open on workspace 2 as tabs, as now.
2. `CMD+A` shows OkaPi and starts it if it does not run.
3. `CMD+D` (launcher), `CMD+Enter` (terminal) and SSH stay as they are and do not depend on
   OkaPi.
4. In phase 7 Sway starts OkaPi instead of the launcher
   ([Deployment.md](Deployment.md#6-start-with-the-device)).

A workspace with a single window normally still shows a title line. Phase 1 checks whether
it can be left out for workspace 1; it takes 25 of 384 units.

## 10. Memory, disk space and cost

| | Known | Limit or open question |
|---|---|---|
| Window | 42 MB, appears after 0.4 s | under 150 MB, under 2 s |
| Gemma | up to 1.6 GB, 1.1 GB if shared pages are divided | |
| Claude | Anthropic [names 4 GB](https://code.claude.com/docs/en/setup) for the computer as the minimum | measured in phase 0 |
| Monitor | | under 25 MB, under 1% of a core |
| Disk | the [SDK package](https://pypi.org/project/claude-agent-sdk/) is a 161 MB download | size after unpacking: phase 0 |

If memory is short, the Gemma process ends while Claude works and starts again later. It is
ready after 3 s with its files in memory, but after up to a minute without them. Dictation
needs Gemma, so it starts again when `Ctrl+T` is pressed.

**With the owner's plan** the SDK
[draws from the normal limits of the plan](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan),
the same ones that Claude Code on other computers uses.

**With an API key** the prices per million tokens, input / output, are: Opus 5.6 $4 / $20,
Sonnet 5.6 $2 / $10, Haiku 5.5 $0.10 / $0.50. A task with ten steps, 40,000 tokens of input
and 5,000 of output costs roughly $0.35 with Opus 5.6 (estimate, with caching). The SDK can
stop a task at a set amount, but this is an estimate too and can be exceeded.

## 11. When something fails

| Failure | What happens |
|---|---|
| Gemma worker ends | the message field stays usable, the next request starts the worker again; Claude works |
| Claude worker ends | the steps so far stay visible; the next message resumes the session |
| No network during a task | the step is marked as failed; "Try again" continues the session |
| Limit of the plan reached | a note with the time when it ends, if known; Gemma answers in the meantime |
| Not signed in | a note with the one command for the terminal |
| Window ends | running commands end with their worker; the log shows an action without a result; Sway restarts the window from phase 7 |
| Monitor ends | systemd starts it again; Home shows "monitor is not running" if `state.json` is older than a minute |
| Disk full | conversation and log cannot be written; the window says so and does not start actions that cannot be logged |
| Power loss while writing | a cut last line in a JSON lines file is skipped, as today |
| Popup program missing | alerts still appear in the bar and in OkaPi |

## 12. Alternatives considered

| Question | Not taken | Reason |
|---|---|---|
| Agent program | [OpenCode](https://opencode.ai/docs/), checked on 2026-12-29, version 2.7.0 | see below |
| Remembering approvals | in the SDK | there would be two places, and Gemma and the keys would not be covered |
| Root rights | sudo without a password | any program of this user could become root without a question |
| Terminal | a terminal page inside OkaPi | foot exists and works without OkaPi; the output of `!` commands appears in the chat |
| Watching the system | a model that reads the values | processor time and cost; fixed limits give the same result every time |

**OpenCode** is an open-source agent for many model providers. With the owner's plan it
[starts Claude Code itself](https://opencode.ai/docs/providers/), which the SDK does without
a program in between. It is a 129 MB download, and there are open reports of a
[growing database](https://github.com/anomalyco/opencode/issues/58436) and
[growing memory use](https://github.com/anomalyco/opencode/issues/56058). Its instructions
and functions would leave Gemma little of its 4096 tokens (estimate). It becomes useful if
the owner wants models of other providers; it would then be one more worker.

## 13. Open technical questions

| # | Question | Answered in |
|---|---|---|
| 1 | Does the current Claude Code run on this kernel with 16 KB memory pages? In version 2.0.14 its built-in search program [did not start](https://github.com/anthropics/claude-code/issues/9462) | phase 0 |
| 2 | Memory and start time of the Claude worker, alone and next to Gemma | phase 0 |
| 3 | Does web search work with the sign-in of a plan? | phase 0 |
| 4 | Can the SDK and `claude --resume` open each other's sessions? | phase 0 |
| 5 | Does "ask" from a hook always reach `can_use_tool`? | phase 0 |
| 6 | How often does Gemma choose the right function? | phase 0 |
| 7 | Can workspace 1 do without the title line? | phase 1 |
| 8 | Does plain `sudo` without a terminal use the askpass program, or must commands be changed to `sudo -A`? | phase 3 |
| 9 | May the user read the system log without root? | phase 5 |
