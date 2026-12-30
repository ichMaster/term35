# Concept: OkaPi, the agent and main shell of the PocketTerm35

**Status:** accepted by the owner on 2026-12-29. On 2026-12-30 its details moved into six
documents, so that each subject is described in one place. The text as it was accepted is in
git, commit `b924bd6`. This document replaces "Later version with Claude" and steps 2 to 4
of the scope in [VISION_pocket_shell.md](VISION_pocket_shell.md).

| Document | Question |
|---|---|
| [UX.md](UX.md) | What does the owner do, and what happens then? Use cases and keys |
| [Design.md](Design.md) | What does it look like? Pictures, colours, sizes, elements |
| [Architecture.md](Architecture.md) | What is it made of? Processes, protocol, models, functions, approvals, monitor |
| [Testing.md](Testing.md) | How is it shown that it works and is safe? |
| [Deployment.md](Deployment.md) | How does it get onto the device, and back off it? |
| [Roadmap.md](Roadmap.md) | In which order is it built? Goals, tasks and acceptance criteria of each phase |

## 1. What it is

OkaPi is an agent, built as a new application with parts of Pocket Shell's code. Pocket Shell
stays on the device as it is. OkaPi is the first thing on the screen after
power-on. The owner types or says what should be done; OkaPi answers, starts programs,
works with files, installs software, changes the configuration of the system, uses git
and the internet. Two models do the work: Gemma on the device for simple requests, and
Claude for complex ones or when the owner asks for it. A separate small process watches
the system and reports problems.

![Home](ui/home.png)

**The name.** The okapi is an animal; the word is the same in English and Ukrainian
("окапі") and ends in Pi, like the computer the program runs on. The file manager is *OkaPi
Commander*, named "Files" in the interface. The program and its folder are called `okapi`.

## 2. What the owner asked for

| Request | Described in |
|---|---|
| Reuse the existing shell | [Architecture, 2](Architecture.md#2-modules) |
| Claude for complex tasks and on demand | [Architecture, 4](Architecture.md#4-which-model-answers), [UC2, UC3](UX.md#uc2-give-a-task-with-several-steps) |
| All resources of the device, internet, git, every bash command | [Architecture, 5](Architecture.md#5-functions), [UC6, UC9, UC10](UX.md#uc6-find-something-on-the-internet) |
| Install and remove programs, configure the system, start programs | [UC7, UC8, UC12](UX.md#uc7-install-and-remove-a-program), [Architecture, 6](Architecture.md#6-approvals-and-safety) |
| A file manager like FAR Commander, fully controlled through the agent | [UC13 to UC15](UX.md#uc13-work-with-files-by-keys), [Design, Files](Design.md#files) |
| Watch the whole system and raise alerts | [Architecture, 7](Architecture.md#7-monitor), [UC16](UX.md#uc16-react-to-an-alert) |
| An interface that does not look like a text terminal | [Design](Design.md) |
| Be the main shell of the device | [Deployment, 6](Deployment.md#6-start-with-the-device), [UC21](UX.md#uc21-switch-on-the-device) |

## 3. Decisions of the owner

Taken on 2026-12-29.

| # | Question | Decision |
|---|---|---|
| 1 | Name | OkaPi, in place of the proposed Lad |
| 2 | Look of the interface | as in the pictures |
| 3 | Sign-in for Claude | the owner's own plan; an API key if the limits of the plan are too small |
| 4 | Root rights | sudo asks for the password in a dialog of OkaPi and remembers it for 15 minutes. Not taken: sudo without a password, because any program of this user could then become root without a question. The present exception for apt and dpkg is removed in phase 3 |
| 5 | Approvals | the four classes Read, Change, System, Owner only |
| 6 | Disk space | a larger SD card before phase 2, 64 GB or more, class A2. The present one has 16 GB with 1.8 GB free and reads about 24 MB/s |

Taken on 2026-12-30.

| # | Question | Decision |
|---|---|---|
| 14 | What becomes of Pocket Shell | It stays on the device with its interface, unchanged. OkaPi is a new application beside it: own package, folder, menu entry, settings and conversations |

**Proposed on 2026-12-30, while the details were written.** They apply unless the owner
decides otherwise.

| # | Question | Proposal |
|---|---|---|
| 7 | Keys for the pages | `Ctrl+H` Home, `Ctrl+F` Files, `Ctrl+I` Alerts, `Ctrl+U` Log, `Ctrl+B` Settings. `Ctrl+F` no longer inserts the text of a file; a question asked while viewing a file sends it along |
| 8 | Marking files | `Space` with an empty field, or `Shift` with arrows. It is not known whether this keyboard can send `Insert` |
| 9 | Terminal page of the original plan | left out. foot stays a program of its own; `!` commands run in the chat |
| 10 | Place on the screen | OkaPi alone on workspace 1, programs as tabs on workspace 2 |
| 11 | Approval by voice | not possible, because one wrongly recognised word would be enough |
| 12 | Default model until phase 6 | Gemma; Claude with `Ctrl+M`, `Ctrl+Enter` or by name |
| 13 | Larger card | a new installation from the README and not a copy of the old card; the old one is kept for two weeks |

## 4. What changes in earlier decisions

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

## 5. Risks that remain even if everything works

1. **Data leaves the device.** Whatever Claude reads is sent to Anthropic: messages, files,
   log lines, pictures of the screen. In the mode Local nothing is sent to it.
2. **A wrong action after an approval.** The log and the copies allow undoing most changes,
   not all of them.
3. **The approvals are not a barrier against every program.** What they cannot prevent is
   listed in [Architecture.md](Architecture.md#limits-of-this-protection).

Risks of the work itself are in [Roadmap.md](Roadmap.md#risks).
