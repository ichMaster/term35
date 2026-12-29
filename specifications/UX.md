# OkaPi: use cases

**Status:** draft of 2026-12-30, written from the accepted
[concept](CONCEPT_agent.md). This document says what the owner does and what happens then.
The look of each page is in [Design.md](Design.md), the technical side in
[Architecture.md](Architecture.md), the phases in [Roadmap.md](Roadmap.md).

**Who uses it:** one person, the owner of the device, an experienced engineer. They hold it
in both hands, type with the thumbs, write and speak Ukrainian and English, and are often
without a network.

## 1. Rules for every page

1. Every action has a key. Touch works as well, but is never the only way.
2. The message field is on every page except the lists that use it for searching. It takes
   three things: a request in plain words, `!` with a command, or speech.
3. `↑` and `↓` move in the page, `Enter` opens the selected element if the field is empty.
   If the field contains text, `Enter` sends it.
4. Every page closes with `Escape` (`Fn+Q` on this keyboard) or with the key that opened it.
5. The owner always sees who answers, what is running, and how to stop it.
6. Nothing is changed without an approval, except by the owner's own keys and `!` commands.
   Deleting always goes to the trash first.
7. The interface is in English. Requests, answers and the search in Actions work in both
   languages.

## 2. Use cases

"Phase" is the phase of the roadmap in which the use case is complete. "Works today" means
that Pocket Shell already has the function.

| # | Use case | Phase |
|---|---|---|
| UC1 | [Ask a question](#uc1-ask-a-question) | 1, works today |
| UC2 | [Give a task with several steps](#uc2-give-a-task-with-several-steps) | 2 |
| UC3 | [Choose who answers](#uc3-choose-who-answers) | 2, Auto in 6 |
| UC4 | [Allow or refuse](#uc4-allow-or-refuse) | 2 |
| UC5 | [Stop](#uc5-stop) | 1, for Claude 2 |
| UC6 | [Find something on the internet](#uc6-find-something-on-the-internet) | 2 |
| UC7 | [Install and remove a program](#uc7-install-and-remove-a-program) | 3 |
| UC8 | [Change the system and undo it](#uc8-change-the-system-and-undo-it) | 3 |
| UC9 | [Run a command](#uc9-run-a-command) | 3 |
| UC10 | [Work with git and GitHub](#uc10-work-with-git-and-github) | 3 |
| UC11 | [See what was done](#uc11-see-what-was-done) | 3 |
| UC12 | [Start and switch programs](#uc12-start-and-switch-programs) | 1 |
| UC13 | [Work with files by keys](#uc13-work-with-files-by-keys) | 4 |
| UC14 | [Work with files by request](#uc14-work-with-files-by-request) | 4 |
| UC15 | [Read and edit a file](#uc15-read-and-edit-a-file) | 4 |
| UC16 | [React to an alert](#uc16-react-to-an-alert) | 5 |
| UC17 | [Speak and listen](#uc17-speak-and-listen) | 1, works today |
| UC18 | [Continue an earlier conversation](#uc18-continue-an-earlier-conversation) | 1, works today |
| UC19 | [Find an action or its key](#uc19-find-an-action-or-its-key) | 1 |
| UC20 | [Work without a network](#uc20-work-without-a-network) | 1, notes for Claude 2 |
| UC21 | [Switch on the device](#uc21-switch-on-the-device) | 7 |

### UC1. Ask a question

**When:** a short question that needs no other source.

1. The owner types on Home or in the chat and presses `Enter`.
2. The question appears on the right. The answer appears as it is written.
3. Under the answer: which model wrote it and how long it took.

**Result:** an answer, saved in the conversation without any action by the owner.
**Otherwise:** the message does not fit into Gemma: it stays in the field with a note, and
`Ctrl+Enter` sends it to Claude (from phase 2).

### UC2. Give a task with several steps

**When:** "Зроби резервну копію фото на флешку і перевір, що все скопіювалось".

1. The owner sends the request, for example with `Ctrl+Enter` directly to Claude.
2. Each step appears as one line: what was done, then a sign for done or failed. `Enter` on a
   line shows the command and its output.
3. Steps that change something ask first (UC4).
4. The owner can already write the next message; it is sent when the task ends.
5. The answer says what was done and what was not.

**Also:** the owner can leave OkaPi during the task. The bar shows that a task is running. If
an approval is waiting, a popup says so.
**Otherwise:** a step fails: Claude tries another way or says what is missing. The network
ends: "Try again" continues at the same place.

### UC3. Choose who answers

1. `Ctrl+M` changes the mode: Auto, Local, Claude. The mode is shown at the top.
2. `Ctrl+Enter` sends one message to Claude whatever the mode is. "Клод, …" or "Claude, …" at
   the beginning does the same, also in a dictation.
3. `Ctrl+Enter` with an empty field sends the last question to Claude again, when Gemma's
   answer was not good enough.

**Before phase 6** the modes are Local and Claude; Local is the default.
**Auto:** if Gemma hands a request over, one line says why, for example "Claude: needs the
internet".

### UC4. Allow or refuse

**When:** a step changes a file or the system.

1. A card shows what will happen, the exact command and what is affected.
2. `Y` allows, `N` refuses, `D` shows details: the full command or the old and new text.
3. For changes at home, `A` allows this kind of change until the end of the conversation. For
   system changes there is no `A`.
4. After `N` the owner can write the reason; Claude continues with it.

**Protection:** if the owner was typing when the card appeared, `Y` and `N` are letters of the
text; only `Ctrl+Y` or a tap allows.
**Never run by OkaPi:** formatting a disk and the other "Owner only" actions. The card shows
the command to copy into the terminal.

### UC5. Stop

1. `Ctrl+C` or the Stop button ends the answer, the task, the dictation or the voice.
2. The line of the interrupted step says "stopped". Finished steps stay done and are in the
   log.
3. The conversation continues with the next message.

### UC6. Find something on the internet

**When:** "Яка погода завтра в Карпатах?" or "знайди, як увімкнути SPI на Pi 5".

1. Claude searches and reads pages; each appears as a step with the address.
2. The answer names its sources; `Enter` on a source opens it in Chromium.

**Protection:** from this moment until the task ends, `A` is not in force: every change asks.

### UC7. Install and remove a program

**When:** "Постав програму для малювання, легку".

1. Claude looks in apt and proposes one with size and reason.
2. The card shows the command, the download size and the space left. `Y`.
3. The password dialog appears if none was entered in the last 15 minutes.
4. Progress in one line. At the end the program can be opened with one key and is on Home.
5. "Видали її" removes it, after an approval, with a list of what else apt would remove.

**Otherwise:** not enough space: OkaPi says how much is missing and does not start. Not in
apt: OkaPi says so; other sources only as an explicit decision of the owner.

### UC8. Change the system and undo it

**When:** "Зроби шрифт у терміналі більшим".

1. Claude reads the configuration and proposes the change; details show old and new lines.
2. After `Y` a copy is saved, the file is changed and the effect is checked.
3. "Поверни як було" or Undo in the log puts the copy back.

**Otherwise:** the file was changed again in the meantime: Undo shows the difference and asks.

### UC9. Run a command

1. The owner types `! df -h`. It runs at once, without a model.
2. The output appears as a block in the chat, shortened to its last lines; `Enter` opens all of
   it. `Ctrl+C` stops the command.
3. The next question can refer to it: "що з цього можна видалити?" sends the output along.

**Programs that need a full terminal** (`nano`, `htop`): the line offers to open foot with this
command.

### UC10. Work with git and GitHub

1. "Закоміть зміни в term35 і запуш": Claude shows the changed files and the message.
2. The commit is a Change, the push is System and asks separately.
3. A pull request is shown as text before it is created.

**First time:** the owner signs in to GitHub once in the terminal. OkaPi shows the command.
**Protection:** `git push --force` asks with a warning that names the branch and the commits
that would be lost.

### UC11. See what was done

1. `Ctrl+U` opens the log: time, action, model, approval, result. Refused actions are there
   too.
2. `Enter` shows the command and output. Undo is offered only where it really works.
3. A question in the field, "що мінялось учора в мережі?", is answered from the log.

### UC12. Start and switch programs

1. Home shows the five programs used most. `Enter` or a tap starts one. If it already runs,
   its window is shown.
2. Any program: `Ctrl+K` and the first letters of its name. By request, "відкрий Luanti":
   Claude from phase 2, Gemma from phase 3.
3. `CMD+A` comes back to OkaPi from everywhere. `CMD+←/→` changes between programs.

**Otherwise:** a program ends at once: OkaPi shows its error message.

### UC13. Work with files by keys

1. `Ctrl+F` opens Files with two panels. `Tab` changes the panel, `Enter` opens.
2. `Space` with an empty field, or `Shift+↑/↓`, marks files.
3. `Ctrl+5` copies the marked files, or the one under the cursor, to the folder of the other
   panel. The owner's own copy, move and new folder do not ask, unless a file would be
   replaced.
4. `Ctrl+8` moves to the trash; the line says how to bring it back.
5. `Ctrl+W` shows one panel in full width with date and rights, with larger rows for touch.
6. `Ctrl+9` opens the other functions: sort, mark by name or date, find, compare, space,
   pack, rights, trash.

**During a long copy** the other functions stay usable; progress and Stop are in one line.
**Otherwise:** a USB stick is removed: the copy stops, the line names the last complete file.

### UC14. Work with files by request

The agent sees both folders, the file under the cursor and the marked files, so "these" and
"to the other side" are clear.

| Request | Result |
|---|---|
| "познач усі фото за листопад" | the files are marked, nothing else happens |
| "позначене в backup, у папку за місяцем" | a plan, then one approval |
| "що тут займає найбільше місця?" | folders sorted by size |
| "перейменуй за датою зйомки" | list of old and new names, then one approval |
| "чим відрізняються ці дві папки?" | the differing files are marked in both panels |

1. More than one file means one plan with number, size and what would be replaced, and one
   approval for the whole plan.
2. The panels show each step. Whatever a key can do, the agent can do as well.
3. Names are enough for most requests. The content of a file goes to Claude only if the task
   needs it.

### UC15. Read and edit a file

1. `Ctrl+3` or `Enter` shows a text or a picture, `Ctrl+4` edits a text.
2. `Shift` with arrows selects lines. A question in the field goes to the model with the
   selected lines, or with the file: "що робить цей рядок?"
3. While editing, `Ctrl+S` saves and `Escape` asks if something is not saved.
4. "Заміни 10 на 12 всюди" shows the old and new lines and asks.

**Otherwise:** the file is too large or not text: OkaPi shows its size and type and offers the
program that opens it.

### UC16. React to an alert

1. A popup appears over any program for a few seconds; the bar shows the number of alerts. An
   alarm also makes a sound and is spoken if headphones are connected.
2. `CMD+A` or a tap shows the page Alerts if there is a new one.
3. `Enter` on an alert asks a model to explain: cause, what it means, a proposed repair. The
   repair asks for approval as usual.
4. `Delete` twice mutes this kind of alert. Muted kinds are in Settings.

**Without a model or network** the list, the values and the times are still there.

### UC17. Speak and listen

1. `Ctrl+T` starts to listen. The text appears in pieces while the owner speaks.
2. `Enter` sends at once; `Ctrl+T` again puts the text into the field to correct it.
3. Answers are read aloud if this is on (`Ctrl+R`). Commands, tables and code are not read;
   the voice says that they are on the screen.
4. Headphones: Settings; from phase 2 also "під'єднай навушники". Paired ones connect by
   themselves.

**An approval cannot be given by voice**, because a wrongly recognised word would be enough.
**Otherwise:** no microphone sound: one line says so, as today.

### UC18. Continue an earlier conversation

1. Home shows the last conversation; `Ctrl+O` lists all, typing searches.
2. After opening, the messages are there and the next question continues it. A task with Claude
   continues the same session.
3. `Delete` twice deletes a conversation.

**Also:** `claude --resume` in the terminal shows the sessions that OkaPi started.

### UC19. Find an action or its key

1. `Ctrl+K` and a few letters, in English or Ukrainian: "voi" or "гол".
2. The list shows matching actions with their keys, then programs, files, conversations, and
   last "send as a message".
3. `Enter` runs the selected line. With an empty field the list shows all actions with keys.

### UC20. Work without a network

1. The mode shows Local and "no network". Questions, device functions, Files, dictation and
   voice work as before.
2. A task that needs Claude stays in the field, with a note. When the network returns, OkaPi
   offers to send it. It does not send it without asking.

### UC21. Switch on the device

1. After power-on OkaPi appears with Home. The field takes text at once; Gemma may need up to a
   minute for the first answer, and the page says so.
2. If OkaPi ends unexpectedly it starts again, with the conversation and the text in the field.
3. After three failures within a minute the launcher opens instead, with a line that names the
   log file. Terminal and SSH work in any case.

## 3. Keys

New meanings are marked with the phase that brings them; the others work today. The letters
work in both keyboard layouts.

| Keys | Action | Phase |
|---|---|---|
| `Enter` / `Shift+Enter` | send, or open the selected element if the field is empty / new line | 1 |
| `Ctrl+Enter` | send to Claude; with an empty field the last question again | 2 |
| `Ctrl+C` | stop; otherwise copy | |
| `Ctrl+K` | Actions, with all keys | |
| `Ctrl+H` | Home | 1 |
| `Ctrl+N` / `Ctrl+O` | new conversation / list of conversations | |
| `Ctrl+M` | who answers | 2 |
| `Y` / `N` / `D` / `A` | allow / refuse / details / allow this kind | 2 |
| `Ctrl+Y` | allow, also while typing | 2 |
| `Ctrl+U` | log | 3 |
| `Ctrl+F` | Files; until then it inserts the text of a file | 4 |
| `Ctrl+I` | Alerts | 5 |
| `Ctrl+B` | Settings, today sound settings | 1 |
| `Ctrl+T` / `Ctrl+L` | talk / language of the dictation | |
| `Ctrl+R` / `Ctrl+G` | read aloud on or off / next voice | |
| `Ctrl+E` | open or close the details in the chat; today the text of files | 2 |
| `PageUp` / `PageDown`, `Ctrl+↑` / `Ctrl+↓` | scroll | |
| `CMD+A` | show OkaPi from any program | 1 |

In Files (phase 4), with the numbers of FAR's function keys, because the keyboard has only F11
and F12:

| Keys | Action |
|---|---|
| `Tab`, `Enter`, `Backspace` | other panel, open, folder above |
| `Space` with an empty field, `Shift+↑/↓` | mark |
| `Ctrl+3` / `Ctrl+4` | view / edit |
| `Ctrl+5` / `Ctrl+6` / `Ctrl+7` / `Ctrl+8` | copy / move or rename / new folder / trash |
| `Ctrl+9` | more functions |
| `Ctrl+W` | one panel in full width |

`Insert`, which marks files in FAR, is not used until it is known whether this keyboard can
send it.

## 4. What the owner must never experience

1. A change to the system that they did not see before.
2. A letter in a sentence that approves something.
3. A running task without a visible way to stop it.
4. A device that cannot be used because OkaPi or a model does not work.
5. A message, password or file that goes to Claude in the mode Local.
