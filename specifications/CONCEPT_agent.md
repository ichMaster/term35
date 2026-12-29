# Concept: OkaPi, the agent and main shell of the PocketTerm35

**Status:** accepted by the owner on 2026-12-29. Nothing described here is built yet; the
next step is phase 0 (section 14). This document replaces "Later version with Claude" and
steps 2 to 4 of the scope in [VISION_pocket_shell.md](VISION_pocket_shell.md).

## 1. What it is

OkaPi is Pocket Shell extended into an agent. It is the first thing on the screen after
power-on. The owner types or says what should be done; OkaPi answers, starts programs,
works with files, installs software, changes the configuration of the system, uses git
and the internet. Two models do the work: Gemma on the device for simple requests, and
Claude for complex ones or when the owner asks for it. A separate small process watches
the system and reports problems.

**The name.** The okapi is an animal; the word is the same in English and Ukrainian
("окапі") and ends in Pi, like the computer the program runs on. The file manager is *OkaPi
Commander*, named "Files" in the interface. From phase 1 the program and its folder are
called `okapi`; until then they keep the name `pocket_shell`.

## 2. What the owner asked for

| Request | Section |
|---|---|
| Reuse the existing shell | 3 |
| Claude for complex tasks and on demand | 4 |
| All resources of the device, internet, git, every bash command | 5 |
| Install and remove programs, configure the system, start programs | 5, 6 |
| A file manager like FAR Commander, fully controlled through the agent | 7 |
| Watch the whole system and raise alerts | 8 |
| An interface that does not look like a text terminal | 9 |
| Be the main shell of the device | 10 |

## 3. Parts

Every part is a separate process, so that one can fail or be restarted without the others.

| Process | Work | State today |
|---|---|---|
| **Window** (GTK 4, libadwaita) | everything on the screen, approvals, the log of actions | exists as Pocket Shell, 42 MB |
| **Gemma worker** (LiteRT-LM) | simple answers, single device functions, speech to text | exists, up to 1.6 GB |
| **Claude worker** (Claude Agent SDK) | complex tasks with many steps | new |
| **Monitor** (Python, no GTK, no model) | reads system values, raises alerts | new |

The Claude worker has the same form as the Gemma worker: a process of its own with its own
Python environment, commands and events as JSON lines. The window therefore needs only
new events: `step` (a function is running or has ended), `ask` (an approval is needed) and
`cost`. Dictation, reading aloud, headphones, saved conversations and the Markdown display
are used as they are.

The device functions (section 5) are one Python module without GTK. The keys, the Gemma
worker and the Claude worker all call the same functions, so an operation behaves the same
whoever started it.

## 4. Models and routing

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
therefore gets only about ten functions and may call one per request. How often it chooses
the right one must be measured on this device before routing is switched on.

### Who answers

The first rule that applies decides:

1. **The owner's choice.** `Ctrl+M` switches between Auto, Local and Claude. "Клод, …" or
   "Claude, …" at the beginning sends one message to Claude, also in a dictation.
2. **A task that is running.** Replies such as "yes, do it" stay with the model that asked.
3. **No network or not signed in:** Gemma, with a note if the task needs Claude.
4. **Fixed rules:** the internet, git, program code, installing, configuration, pictures,
   several steps, or a text too long for Gemma go to Claude.
5. **Gemma decides** about the rest: it answers, calls one function, or calls
   `ask_claude`. An invalid or failed call also goes to Claude.

Every answer shows which model wrote it. `Ctrl+Enter` sends a message to Claude in place
of `Enter`. With an empty message field it sends the last question to Claude again.

**Changing the model within a conversation.** Claude receives the earlier messages as
text. Gemma receives only questions and final answers, the latest that fit. The
conversation file of the shell stores all messages and the id of the Claude session; the
session itself stays in Claude Code's own folder, so that `claude --resume` can open it.

**Which Claude model:** Opus 5.6 by default, Sonnet 5.6 or Haiku 5.5 as a setting.

### OpenCode: not now

[OpenCode](https://opencode.ai/docs/) is an open-source agent for many model providers.
Checked on 2026-12-29, version 2.7.0:

| Question | Finding |
|---|---|
| Claude with the owner's plan | possible, but OpenCode then [starts Claude Code itself](https://opencode.ai/docs/providers/). The Claude Agent SDK does the same without a program in between |
| Control from our window | possible: it has an HTTP interface for sessions, approvals and Stop. An SDK is documented for TypeScript only |
| Gemma on the device | not useful: with 4096 tokens there is little space left after the instructions and functions of a coding agent (estimate) |
| Disk and memory | 129 MB download next to Claude Code; there are open reports of a [growing database](https://github.com/anomalyco/opencode/issues/58436) and [growing memory use](https://github.com/anomalyco/opencode/issues/56058) |
| Its own interface | a terminal program, which is what section 9 moves away from |

It becomes useful if the owner wants models of other providers, for example with a ChatGPT
or GitHub Copilot plan. It would then be one more worker next to Claude and Gemma. For this
reason the events between window and workers must not contain anything specific to Claude.

## 5. Functions

| Group | Examples | Gemma | Claude |
|---|---|---|---|
| Programs | list, open, switch to, close | yes | yes |
| State | temperature, memory, disk, network, alerts | yes | yes |
| Sound | connect headphones, choose the voice, read aloud on or off | yes | yes |
| Files | everything in OkaPi Commander | simple ones | yes |
| Bash | any command | no | yes |
| Packages | find, install, remove, update with apt | no | yes |
| System | services, logs, Wi-Fi, configuration files, power | no | yes |
| Internet | search, read a page, download | no | yes |
| Git and GitHub | clone, commit, branch, push, pull request | no | yes |
| Screen | take a picture of the screen and look at it | no | yes |

Bash, reading and editing files, web search and web pages come with the Claude Agent SDK.
The other groups are added as our own functions. A line that begins with `!` runs
directly in bash, without any model and without a question, because the owner typed it.

For GitHub the owner signs in once on the device. The models never receive passwords or
keys; a password is typed into a separate dialog that goes to the program asking for it.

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
2. After OkaPi has read something from the internet in a task, `A` is not in force until the
   task ends. A page can contain text that tries to give the model orders.
3. An approval takes `Y` or `N` only if the message field was empty when it appeared.
   Otherwise a letter typed at that moment could approve it. `Ctrl+Y` always works.
4. Before a system file is changed, a copy is saved. Every action is logged: time, model,
   command, approval, result, and how to undo it if that is known.
5. The models may not read files with keys and passwords: `~/.ssh`, the sign-in files of
   Claude and GitHub, the browser profile.
6. `Ctrl+C` stops the task. Commands already completed stay in the log.

In the SDK a hook sees every call first; there OkaPi logs it, assigns the class and refuses
"Owner only". The `can_use_tool` callback asks the owner. Read-only commands
[do not reach that callback](https://code.claude.com/docs/en/agent-sdk/permissions),
which matches the class Read.

**Limits of this protection.** An approved script can do anything the user account can do,
including reading the files of rule 5.
The SDK also has a sandbox for bash, but its
[documentation](https://code.claude.com/docs/en/sandboxing) says it is not a security
boundary, so this concept does not rely on it.

## 7. Files: OkaPi Commander

![Files page](ui/files.png)

**As in FAR:** two panels, `Tab` changes the panel, `Insert` marks, `Enter` opens, and the
copy goes from the active panel to the other one. The numbers are those of FAR's function
keys, pressed with `Ctrl`: 3 view, 4 edit, 5 copy, 6 move or rename, 7 new folder,
8 delete. On this keyboard only F11 and F12 are confirmed, on the Fn layer.

**Different from FAR:** the line at the bottom takes requests in plain words, typed or
spoken, as well as commands after `!`. The agent sees both folders, the file under the
cursor and the marked files, so "these" and "to the other side" are clear.

**Full control through the agent.** Whatever a key can do, the agent can do with the same
function: open a folder, sort, mark by name, date, size or type, copy, move, rename many
files, delete, restore, pack and unpack, find by name or content, compare the panels, show
what takes the space, view, edit, change rights. The panels show each step.

| Request | Result |
|---|---|
| "познач усі фото за листопад" | the files are marked, nothing else happens |
| "позначене в backup, у папку за місяцем" | a plan as in the picture, then one approval |
| "що тут займає найбільше місця?" | folders sorted by size |
| "перейменуй за датою зйомки" | list of old and new names, then one approval |
| "чим відрізняються ці дві папки?" | the differing files are marked in both panels |

1. More than one file means one plan with number, size and what would be replaced, and one
   approval for the whole plan.
2. Delete moves to the trash. Final deletion belongs to the class System.
3. Copying runs in the background with progress and Stop.
4. Names are enough for most requests. A file's content goes to Claude only if the task
   needs it.

Two panels are an exception to "nothing ever splits the screen". Each shows about 25
characters of a name. `Ctrl+W` widens the active panel to the full screen with size, date
and rights. The rows are 21 px high, about 3 mm: good for keys, too small for a finger.
With touch, the wide view has taller rows. Until this page is ready, `mc` is installed on
the device.

## 8. Monitoring and alerts

![Alerts page](ui/alerts.png)

The monitor compares values with fixed limits. No model runs for this: Gemma uses all four
processor cores while it answers, and asking Claude every minute would cost money. A model
is used when the owner presses Explain: it receives the alert with the measured values and
related log lines, explains the cause and proposes a repair, which needs approval as usual.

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
| OkaPi itself | shell | an approval is waiting, the Claude limit is reached | |

The limits are starting values and can be changed. **The battery of the device cannot be
watched**, because the hardware does not report its level
([README](../README.md#battery)).

1. An alert appears over any program and as a number in the bar at the bottom. An alarm
   also makes a sound, and is spoken if headphones are connected.
2. An alert is reported once, stays in the list until the cause is gone, and is repeated
   only if it returns. Each kind can be muted.
3. The monitor repairs nothing by itself.
4. It runs as a service of the user, also when the window is closed. Target: under 25 MB
   and under 1% of one processor core.

## 9. Interface

Pocket Shell looks like a terminal: one stream of text, `>` before questions, text in
square grey boxes, a status line with `|`. The keys work well, so the proposal keeps them
and changes only the look.

![Home](ui/home.png)
![Chat with an approval](ui/chat.png)
![Actions](ui/actions.png)

1. **Home** is the first page: alerts, the last conversation, programs, the state of the
   device, and the message field.
2. **The message field is on every page** and takes the same three things everywhere: a
   request, `!` with a command, or speech.
3. **Chat:** the question in a coloured box on the right, the answer across the full
   width, each step of the agent as one line that opens with `Enter`. An approval is a
   card with large buttons and its keys.
4. **Actions (`Ctrl+K`)** replaces the row of buttons at the top. It finds actions,
   programs, files and conversations by typing in either language, runs them, and shows
   the key of each. It includes the list of keys made for Pocket Shell.
5. **Colour has a meaning:** green dot Gemma, orange dot Claude, blue the selected
   element, yellow warning or approval, red alarm. The word is always there as well.
6. **Sizes:** text 15 px, secondary text 12.5 px, buttons that matter 38 to 40 px, about
   5.5 mm on this screen. Icons come from the system icon theme, no emoji.
7. **Motion** only where it shows that something is running.

The pictures are drawings in the real size of the screen, 512x384 units, made from
[ui/mockups.html](ui/mockups.html). They can all be built from GTK 4 and libadwaita
widgets. The current view is one text field; it becomes a list in which each answer keeps
its own text field with the existing Markdown converter.

## 10. Main shell

1. Sway starts OkaPi instead of the launcher and starts it again if it ends unexpectedly.
2. `CMD+A` returns to OkaPi from any program. Programs open as tabs, as now.
3. `CMD+D` (launcher), `CMD+Enter` (terminal) and SSH stay as they are and do not depend on
   OkaPi. If OkaPi does not start, the device remains usable.
4. bash stays the login shell. The stock desktop stays installed.

## 11. Memory, disk space and cost

| | Known | Open |
|---|---|---|
| Memory (4 GB) | window 42 MB, Gemma up to 1.6 GB | memory of the Claude process; Anthropic [names 4 GB](https://code.claude.com/docs/en/setup) as the minimum |
| Disk (1.8 GB free) | the [SDK package](https://pypi.org/project/claude-agent-sdk/) with Claude Code is a 161 MB download | its size after unpacking |

If memory is short, the Gemma process ends while Claude works and starts again later. It
is ready after 3 s with its files in memory, but after up to a minute without them.

**Cost with the owner's plan.** Signed in with a Claude plan, the SDK
[draws from the normal limits of the plan](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan),
the same ones that Claude Code on other computers uses. Anthropic's
[terms](https://code.claude.com/docs/en/legal-and-compliance) speak of "ordinary,
individual usage of Claude Code and the Agent SDK" and forbid developers to offer this
sign-in to other people. The repository is public, so its instructions must tell others to
use an API key.

**Cost with an API key.** Prices per million tokens, input / output: Opus 5.6 $4 / $20,
Sonnet 5.6 $2 / $10, Haiku 5.5 $0.10 / $0.50. A task with ten steps, 40,000 tokens of
input and 5,000 of output costs roughly $0.35 with Opus 5.6 (estimate, with caching). The
SDK can stop a task at a set amount, but this is an estimate too and can be exceeded.

## 12. What changes in earlier decisions

| Earlier decision | With this concept |
|---|---|
| Everything from apt | the Claude Agent SDK comes from PyPI into its own folder, like LiteRT-LM |
| No background process, no root | the monitor is a service of the user; root through sudo after an approval |
| Automatic routing off until switched on | on, after it has passed its test |
| Nothing splits the screen | two panels in Files |
| No editing of files | the agent edits files; Files has a simple text editor |
| The local model calls no functions | about ten, one per request |

Unchanged: Python, GTK 4 and libadwaita, the Agent SDK as the only way to Claude, sessions
in Claude Code's folder, every action has a key, no Electron, no WebKit.

## 13. Decisions of the owner

Taken on 2026-12-29.

| # | Question | Decision |
|---|---|---|
| 1 | Name | OkaPi, in place of the proposed Lad |
| 2 | Look of the interface | as in the pictures |
| 3 | Sign-in for Claude | the owner's own plan; an API key if the limits of the plan are too small |
| 4 | Root rights | sudo asks for the password in a dialog of OkaPi and remembers it for 15 minutes. Not taken: sudo without a password, because any program of this user could then become root without a question |
| 5 | Approvals | the four classes of section 6 |
| 6 | Disk space | a larger SD card before phase 2, 64 GB or more, class A2. The present one has 16 GB with 1.8 GB free and reads about 24 MB/s |

For decision 4: apt and dpkg already work without a password today, and a package can run
any command as root. That exception is removed in phase 3, when the dialog works.

## 14. Phases

Each phase ends with something usable on the device and with the owner's check.

| Phase | Result | Check |
|---|---|---|
| 0. Measurements (next) | no interface: the SDK runs on the device, the owner has signed in | memory, disk, time to the first word; web search with the plan; `claude --resume` opens a session made by the SDK; Gemma's choice of function on 40 requests in Ukrainian |
| 1. New look | Home, chat and Actions with the functions of today | every action without touch; under 150 MB; start under 2 s |
| 2. Claude in the chat | switching by hand, steps, approvals, Stop | a file is changed after an approval, and not after a refusal |
| 3. Work on the system | packages, services, git, sudo dialog, log and undo | a program is installed, configured and removed again; a push to GitHub |
| 4. Files | two panels, by keys and through the agent | the five requests of section 7 |
| 5. Monitor | alerts, list, Explain | every alert is produced once artificially and appears once |
| 6. Routing | Auto works | on 60 requests at most 3 complex ones stay with Gemma, and no simple device command fails |
| 7. Main shell | OkaPi starts with the device | power-on, a forced crash, and work without network |

Phases 4 and 5 do not depend on Claude and can be moved forward.

## 15. Open risks

1. **Claude Code on this device.** On a Pi 5 with the same kind of kernel (16 KB memory
   pages) the search program built into Claude Code 2.0.14
   [did not start](https://github.com/anthropics/claude-code/issues/9462). The report was
   closed without a fix. Phase 0 checks the current version; if it fails, ripgrep from apt
   is the first thing to try.
2. **Gemma chooses the wrong function.** Then the fixed rules become wider and more
   requests go to Claude.
3. **Data leaves the device.** Whatever Claude reads is sent to Anthropic: messages, files,
   log lines, pictures of the screen. In the mode Local nothing is sent to it.
4. **A wrong action after an approval.** The log and the copies allow undoing most changes,
   not all of them.
