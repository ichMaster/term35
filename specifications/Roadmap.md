# OkaPi: roadmap

**Status:** draft of 2026-12-30, written from the accepted
[concept](CONCEPT_agent.md). This is the only place where the state of the phases is kept.
Tasks are ticked when they are finished and checked.

| Phase | Result | State |
|---|---|---|
| [Prototype](#prototype-remaining-work) | Pocket Shell with Gemma, voice, conversations | written; the owner's check is left |
| [0](#phase-0-measurements) | the facts on which the design depends | in work |
| [1](#phase-1-new-look) | OkaPi as a new application: new interface, today's functions | |
| [2](#phase-2-claude-in-the-chat) | Claude works in the chat, with approvals | |
| [3](#phase-3-work-on-the-system) | programs, configuration, git, log and Undo | |
| [4](#phase-4-files) | Files by keys and by request | |
| [5](#phase-5-monitor) | alerts with explanations | |
| [6](#phase-6-automatic-choice-of-the-model) | Auto chooses the model | |
| [7](#phase-7-main-shell) | OkaPi starts with the device | |

**Order.** The phases follow each other. Two parts do not need Claude and can be done any time
after phase 1: Files by keys (4.1 to 4.7) and the monitor without explanations (5.1 to 5.7).

**Every phase is finished when, in addition to its own criteria:**

1. all unit, protocol and safety tests pass on the Mac and on the device;
2. the version is installed as in [Deployment.md](Deployment.md) and the short check passed;
3. the change log, the keys, the README and changed files in `device/` are up to date;
4. measured values that differ from the documents are corrected there;
5. the owner has checked the points of the phase on the device;
6. the work is committed and pushed.

## Prototype: remaining work

**Goals**

1. Everything that is written is also installed and seen on the device.
2. The owner has confirmed what a test cannot: touch, voice, headphones.

**Tasks**

- [x] P.1 Test the page Keys on the device in an invisible window; look at its pictures
- [x] P.2 Install it, compare the checksums, commit
- [ ] P.3 The owner tries typing, stop, conversations, dictation, reading aloud, headphones
- [ ] P.4 Correct what was found

**Acceptance criteria**

1. The page Keys shows every key of [KEYBINDINGS.md](../docs/KEYBINDINGS.md) and closes with
   its key.
2. A question can be typed, answered, stopped and found again without touching the screen.
3. A spoken question gets a spoken answer through the headphones.

## Phase 0: Measurements

**Goals**

1. Know whether Claude Code and the Agent SDK run on this device, and what they cost in memory,
   disk space and time.
2. Know how well Gemma chooses a function from a request in Ukrainian.
3. Answer questions 1 to 6 of [Architecture.md](Architecture.md#13-open-technical-questions)
   before any interface is built on them.

**Needs:** the device online, 1 GB of free disk space, the owner for one sign-in.

**Tasks**

- [ ] 0.1 Install the SDK into `~/claude-sdk/venv`; note version, size and free space
- [ ] 0.2 The owner signs in once with `claude` in the terminal
- [ ] 0.3 Check that Claude Code starts and its file search works on this kernel; otherwise
  ripgrep from apt
- [ ] 0.4 Measure memory, start time and time to the first word, five times each: Claude alone,
  Claude next to Gemma, Gemma after a restart
- [ ] 0.5 Try web search and reading a page with the sign-in of the plan
- [ ] 0.6 Open a session of the SDK with `claude --resume`, and the other way round
- [ ] 0.7 Test the approvals: which calls reach the hook, which reach `can_use_tool`, what a
  refusal and `interrupt()` do
- [ ] 0.8 Write 40 requests in Ukrainian with the right function; count Gemma's right choices and
  the time for one choice
- [ ] 0.9 Check which keys of the keyboard arrive in GTK, among them `Insert` and `Ctrl` with
  digits
- [ ] 0.10 Write the results into `docs/MEASUREMENTS.md`, correct the documents

**Acceptance criteria**

1. Claude reads a file, changes it after a permission given in a test script, and leaves it
   unchanged after a refusal.
2. Every question has a measured answer in `docs/MEASUREMENTS.md`, with date, version and
   command.
3. These decisions are written down:

   | Result | Decision |
   |---|---|
   | Claude, Gemma and window need together more than 3.2 GB | Gemma ends while Claude works |
   | web search does not work with the plan | search through a function of our own, or an API key; the owner decides |
   | "ask" from the hook does not always reach the callback | the hook waits for the decision itself |
   | Gemma chooses right in fewer than 32 of 40 | wider fixed rules; Gemma gets only the functions it chooses reliably |
   | Claude Code does not run at all | stop, and choose another way to Claude with the owner |

## Phase 1: New look

**Goals**

1. The program looks like the pictures in [Design.md](Design.md) and no longer like a text
   terminal.
2. OkaPi is a new application and has all functions of the prototype. Pocket Shell stays on the
   device beside it, unchanged.
3. OkaPi is installed in versions that can be exchanged.

**Tasks**

- [ ] 1.1 New package `okapi` beside `pocket_shell`, with copies of the modules that are used
  again, arranged as in [Architecture.md](Architecture.md#2-modules); own application id and
  menu entry
- [ ] 1.2 Copy the conversations of Pocket Shell once into the new folder
- [ ] 1.3 Style sheet with the colours and sizes; common widgets: header, message field, row,
  card, note
- [ ] 1.4 Chat as a list: my message, answer with Markdown, code block, model and time
- [ ] 1.5 Home with the last conversation, programs and state of the device
- [ ] 1.6 Functions `programs`, `state` and `sound`: list, start, show and close programs, read
  values, headphones
- [ ] 1.7 Actions with search in both languages, including the page Keys
- [ ] 1.8 Conversations, Settings, Headphones, Listening
- [ ] 1.9 `CMD+A`, workspace 1 for OkaPi; try to leave out the title line
- [ ] 1.10 Window tests in the repository as `tests/window/`, one for each page
- [ ] 1.11 `tools/deploy.sh` and `tools/back.sh`
- [ ] 1.12 Pocket Shell and OkaPi open at the same time: one Gemma only, with a clear message

**Acceptance criteria**

1. The window tests reach every action of UC1, UC5, UC12, UC17, UC18, UC19 and UC20 with keys
   only.
2. Every page works at 512x343 without cut texts, and the selected element is always visible.
3. Under 150 MB when idle, under 2 s until the field takes text.
4. The conversations of Pocket Shell are in the list and can be continued; Pocket Shell still
   starts, and its files have the same checksums as before.
5. A version is installed and changed back once, each with one command.
6. The owner compares the pages with the pictures and accepts them, including the size of the
   text.

## Phase 2: Claude in the chat

**Goals**

1. The owner can give Claude tasks with several steps, see each step and stop it.
2. Nothing is changed without an approval, and this is proved by tests.
3. A conversation can use both models and can be continued later.

**Needs:** phase 0 with the result that Claude runs; phase 1; the larger card.

**Tasks**

- [ ] 2.1 Move to the larger SD card with the owner
  ([steps](Deployment.md#12-larger-sd-card))
- [ ] 2.2 Protocol: new commands and events; a stand-in for the Claude worker
- [ ] 2.3 `rules.py` with the table of commands and `commands.jsonl` with at least 150 examples
- [ ] 2.4 `approvals.py`: valid permissions, `A`, the rule about the internet
- [ ] 2.5 Claude worker: messages, steps, hook, `can_use_tool`, stop, costs, model, resume
- [ ] 2.6 Writing the log of actions and the copies of files (the page comes in phase 3)
- [ ] 2.7 Approval card, Details with old and new lines, steps, Stop
- [ ] 2.8 Local and Claude with `Ctrl+M`, `Ctrl+Enter`, "Клод, …"
- [ ] 2.9 Session id in the conversation file; earlier messages for the other model
- [ ] 2.10 Notes for: no network, not signed in, limit of the plan, failed step, "Try again"
- [ ] 2.11 The word "working" in the bar during a task; popup and sound when an approval waits
  and OkaPi is not visible, until phase 5 with a simple message of Sway
- [ ] 2.12 Safety tests S1 to S7 and S10 to S12

Commands with sudo are refused in this phase, with the note that they come in phase 3.

**Acceptance criteria**

1. A file is changed after `Y`. It is unchanged after `N`, after Stop, and after the window was
   ended while the card was open.
2. All safety tests of the phase pass; no command of `commands.jsonl` gets a class that is too
   low.
3. A task with at least five steps is finished, among them a search on the internet and a
   change of a file.
4. `Ctrl+C` ends a running command within 2 seconds, and the conversation continues.
5. A conversation goes from Gemma to Claude and back, is closed, and is continued on the next
   day.
6. In the mode Local no connection to Anthropic is opened.
7. With the network off, every request gets an answer from Gemma or a clear note.

## Phase 3: Work on the system

**Goals**

1. OkaPi installs, configures and removes programs and works with git and GitHub.
2. The owner sees everything that was done and can undo what can be undone.
3. Root rights are given only through the password dialog, for one approved command.

**Tasks**

- [ ] 3.1 `askpass.py`, the socket, the password dialog, 15 minutes
- [ ] 3.2 Safety tests S8 and S9; then remove the exception for apt and dpkg
  ([order](Deployment.md#9-sudo))
- [ ] 3.3 Functions `packages`: find, install, remove, with size and what else is removed
- [ ] 3.4 Functions `system`: services, logs, Wi-Fi, restart and shutdown
- [ ] 3.5 Copies of system files, Undo with a check for later changes
- [ ] 3.6 Page Log with Undo and questions about it
- [ ] 3.7 `!` commands: output in the chat, stop, foot for programs that need a terminal
- [ ] 3.8 git and `gh`; the owner signs in to GitHub; warning at `--force`
- [ ] 3.9 Function `screen`: picture of the screen for Claude
- [ ] 3.10 Gemma calls the functions `programs`, `state` and `sound` in the mode Local

**Acceptance criteria**

1. "Install a program for drawing" ends with a program that starts from Home. "Remove it"
   leaves the list of packages as it was before, apart from those the owner wanted to keep.
2. The font of the terminal is changed by request and put back with Undo; the file is
   identical to the original.
3. A commit in a test repository is made and pushed to GitHub, each with its own approval.
4. sudo without an approved command in OkaPi gets no password. The password of the test is
   found in no file, log or event.
5. The log contains every action of this check, also the refused ones.
6. `apt` and `dpkg` no longer run as root without a password.
7. In the mode Local, "відкрий Chromium" and "під'єднай навушники" work without a network.

## Phase 4: Files

**Goals**

1. A file manager with two panels that is quick to use with keys, like FAR.
2. Everything that a key can do can also be asked for in plain words.
3. No file is lost through an error of the owner or of a model.

**Tasks, by keys** (possible after phase 1)

- [ ] 4.1 Functions `files`: list, sort, mark, copy, move, rename, new folder, trash, restore,
  find, compare, space, pack, rights
- [ ] 4.2 Page with two panels and one panel, marks, keys as in
  [UX.md](UX.md#3-keys)
- [ ] 4.3 Copying in the background with progress, Stop, free space checked before
- [ ] 4.4 Question before a file is replaced; trash and restore
- [ ] 4.5 View for text and pictures, simple editor
- [ ] 4.6 More functions (`Ctrl+9`)
- [ ] 4.7 USB sticks: appear, disappear, are ejected

**Tasks, by request** (after phase 2)

- [ ] 4.8 The state of the panels (folders, marks, cursor) for both models
- [ ] 4.9 Plans with one approval; steps shown in the panels
- [ ] 4.10 Questions about a file or selected lines
- [ ] 4.11 `Ctrl+F` opens Files; the old page for inserting files is removed

**Acceptance criteria**

1. The five requests of [UC14](UX.md#uc14-work-with-files-by-request) give the described result,
   typed and spoken.
2. Every function works with keys on the folder with difficult names, without a wrong or lost
   file; checksums before and after are equal.
3. A folder with 5,000 files opens in under 1 second.
4. A stick removed during a copy, a full disk and missing rights each give a clear message, and
   the source is unchanged.
5. Deleted files are restored to their old place.
6. The owner uses Files for a day in place of the terminal and confirms the size of the rows.

## Phase 5: Monitor

**Goals**

1. The owner learns of a problem before it causes damage, whatever program is on the screen.
2. The alerts are few and correct enough that they are read.
3. A model explains an alert when the owner asks for it.

**Tasks, without a model** (possible after phase 1)

- [ ] 5.1 Checks for all values of the table in
  [Architecture.md](Architecture.md#7-monitor), each with a test from recorded data
- [ ] 5.2 Alerts: beginning, end, margin at the limit, muting, history
- [ ] 5.3 Service of the user with a memory limit
- [ ] 5.4 `mako` with the look of the picture, above full-screen programs too
- [ ] 5.5 Number of alerts in the bar, page Alerts, alert on Home
- [ ] 5.6 Sound and spoken alarms
- [ ] 5.7 Measure for one day in normal use; correct the limits

**Tasks, with a model** (after phase 2)

- [ ] 5.8 Explain: alert, values, related log lines; repair through an approval
- [ ] 5.9 Alerts of OkaPi itself: waiting approval, limit of the plan

**Acceptance criteria**

1. Every kind of alert is produced once, artificially or with recorded data, and appears exactly
   once, over a full-screen program too.
2. The alert goes away when the cause is gone.
3. In one day of normal use no alert appears that the owner calls wrong.
4. Under 25 MB and under 1% of one core over 10 minutes.
5. After the monitor is ended by force it runs again within 10 seconds.
6. Explain names the right cause for a full disk and proposes a repair that asks first.

## Phase 6: Automatic choice of the model

**Goals**

1. The owner no longer has to think about which model answers.
2. Simple requests stay on the device and are quick; complex ones go to Claude.

**Needs:** phases 2 to 5, because the choice depends on the functions that exist.

**Tasks**

- [ ] 6.1 60 requests with the right model: 30 simple, 30 complex; 20 of them are kept aside
- [ ] 6.2 Fixed rules in `router.py`
- [ ] 6.3 `ask_claude` for Gemma, treatment of invalid calls
- [ ] 6.4 Mode Auto, the line with the reason, `Ctrl+Enter` for a second answer
- [ ] 6.5 Log of the choices, so that wrong ones can be collected in use
- [ ] 6.6 Measure, adjust, measure with the 20 that were kept aside

**Acceptance criteria**

1. On the 60 requests at most 3 complex ones stay with Gemma, and no simple device command
   fails.
2. A command such as "відкрий Files" is carried out in at most 5 seconds with Gemma loaded. The
   value is corrected after phase 0 if the measurement shows that it cannot be reached.
3. Without a network Auto behaves like Local.
4. After one week of use the owner decides whether Auto becomes the default.

If the first criterion is not met, Auto stays off and the choice stays with the owner.

## Phase 7: Main shell

**Goals**

1. The device starts into OkaPi and is ready for a request.
2. The device stays usable whatever happens to OkaPi.

**Tasks**

- [ ] 7.1 `start.sh` with the three reactions of
  [Deployment.md](Deployment.md#6-start-with-the-device)
- [ ] 7.2 Restore the conversation and the text in the field after a crash
- [ ] 7.3 Change the Sway configuration, first in the invisible Sway
- [ ] 7.4 Tests of failures F1 to F8
- [ ] 7.5 README: installation of the whole system for other people, with an API key
- [ ] 7.6 Description of daily use in `docs/`

**Acceptance criteria**

1. After power-on Home appears without any action. The time is measured and compared with the
   start into the launcher today.
2. After a forced end OkaPi is back within 5 seconds, with the conversation and the text.
3. With an error built into the start, the launcher opens after the third attempt; terminal and
   SSH work.
4. All of UC1 to UC21 work without a network, or say clearly what needs it.
5. The way back to the launcher and to the stock desktop is tried once.
6. The owner uses the device for one week with OkaPi as the main shell and accepts it.

## Not planned

Several conversations at the same time, a Ukrainian interface, models of other providers, an
approval by voice, control from another computer, automatic repairs by the monitor, and a
package for other devices. Each would need a decision of the owner and an entry here.

## Risks

| Risk | Phase | Reaction |
|---|---|---|
| Claude Code does not run on this kernel | 0 | see the decisions of phase 0 |
| Memory is too small for both models | 0, 2 | Gemma ends while Claude works |
| Gemma chooses wrong functions | 0, 6 | wider fixed rules, more requests to Claude, or Auto stays off |
| The list of chat messages is slow with cairo | 1 | show only the last messages and load older ones when scrolling |
| The limits of the plan are too small | 2 | Sonnet or Haiku as a setting, or an API key |
| A change in the SDK breaks the worker | from 2 | fixed version, tests before every update |
| The device is not reachable for tests | every | work on the parts that can be tested on the Mac: rules, router, approvals, monitor checks |
