# OkaPi: design of the interface

**Status:** draft of 2026-12-30, written from the accepted
[concept](CONCEPT_agent.md). The owner accepted the pictures of Home, the approval in the
chat, Actions, Files and Alerts on 2026-12-29; since then only small details in them were
corrected. The other thirteen were drawn on 2026-12-30 in the same style. What happens on
each page is in [UX.md](UX.md).

The pictures are drawings, not photographs of a program. They have the real size of the
screen and are made from [ui/mockups.html](ui/mockups.html) with
[ui/render.sh](ui/render.sh). To change a page, change the HTML file first, render it, and
then this document.

## 1. Screen

| | |
|---|---|
| Size | 640x480 pixels, 3.5 inches, Sway scale 1.25: **512x384 units** |
| One millimetre | about 7.2 units; a finger needs about 40 units |
| Bar at the bottom | 16 units |
| Height for a page | 368 units without the title line of Sway, 343 with it |
| Text | about ten lines of 15 px next to the header and the message field |

Every page must work at 343 units. The pictures show 368. All sizes below are in units and
written as px, as in the style sheets of GTK.

## 2. Principles

1. One page at a time covers the whole window. There are no sidebars. Only Files has two
   panels.
2. Everything that is not the answer itself is one line until it is opened.
3. The selected element is always visible. Without it the keyboard cannot be used.
4. Colour has a meaning, and the word is always there as well.
5. Something moves only if something is running.
6. No emoji. Icons come from the system icon theme in their one-colour form.

## 3. Colours

One dark theme. The names are used as named colours in the style sheet.

| Name | Value | Used for |
|---|---|---|
| `bg` | `#17191c` | page |
| `raised` | `#23262b` | cards, message field, code |
| `high` | `#30343b` | buttons |
| `line` | `#363a42` | borders |
| `text` | `#eef0f2` | text |
| `soft` | `#a9afb8` | secondary text; `#d0d8e2` on a selected element |
| `blue` | `#6cb0f0` | main button, border of the active element |
| `select` | `#23507a` | selected element, the owner's messages |
| `green` | `#79c99a` | Gemma, step done |
| `orange` | `#eba06f` | Claude |
| `amber` | `#efc062` | warning, approval, marked file |
| `red` | `#f08078` | alarm, recording |

Contrast, calculated with the formula of WCAG 2. Text needs 4.5, borders and dots need 3.

| Text or sign | on `bg` | on `raised` | on `high` | on `select` |
|---|---|---|---|---|
| `text` | 15.4 | 13.3 | 10.9 | 7.4 |
| `soft` | 8.0 | 6.9 | 5.7 | 3.8, so `#d0d8e2` with 5.8 |
| `blue` | 7.6 | 6.6 | 5.4 | 3.6, border only |
| `green` | 8.9 | 7.7 | 6.3 | 4.3, dot only |
| `orange` | 8.2 | 7.1 | 5.8 | 3.9, dot only |
| `amber` | 10.4 | 9.0 | 7.4 | 5.0 |
| `red` | 6.8 | 5.8 | 4.8 | 3.2, dot only |

Text on a blue button is `#0c1a28` (7.6), on an amber label `#201804` (10.4).

## 4. Text and sizes

| Use | Size |
|---|---|
| Text, message field, titles (titles semibold) | 15 px |
| Steps | 13.5 px |
| Secondary text, group titles | 12.5 px |
| Keys in frames, labels in the header | 11.5 to 12 px |
| Code, commands | 12.5 px, fixed width |
| File names in two panels / in one panel | 13 px / 14 px |

Fonts: Inter for text, DejaVu Sans Mono for code. If `fonts-inter` is missing, the system
font is used.

| Element | Size |
|---|---|
| Header | 34 high |
| Message field | 40 high, grows to four lines |
| Main buttons / buttons in rows | 38 / 32 to 36 high |
| Row in lists with one line / two lines | 38 / 44 to 46 |
| Row in Actions | 34 |
| Row in Files: two panels / one panel | 21 / 34 |
| Corners: cards / buttons and rows | 12 / 9 |
| Distance from the edge of the screen | 12; 8 for fields and lists |

The rows in the view with two panels are smaller than a finger. This is accepted, because
Files is used with keys; for touch there is the view with one panel.

## 5. Elements

| Element | Description |
|---|---|
| **Header** | title on the left; labels on the right: the model with its dot, running time, number of alerts. A tap on the model does the same as `Ctrl+M`, a tap on the alerts opens them |
| **Message field** | grey hint, microphone, send button. While a task runs, Stop is in place of send. While listening, the border is red and a second line shows time, level, and two buttons |
| **My message** | box in `select`, on the right, at most 86% wide |
| **Answer** | plain text in full width without a box. Below it one line in `soft`: model and time |
| **Step** | one line: sign, what was done. Running: a turning ring and `text` colour. Failed: a red cross and the word "failed" |
| **Block of code or output** | fixed width on `raised`; long lines can be scrolled sideways; output shows the last eight lines |
| **Approval card** | border in `amber`; question, class at the right, command, one line about the effect, buttons with keys. Always completely visible: the chat scrolls to it |
| **Plan card** in Files | border in `blue`; what, how many, how large; who proposes it; two buttons |
| **Row** | name, detail, value or key on the right. Selected: `select` |
| **Alert** | dot with its level, text, time, button |
| **Dialog** | only for the password and for unsaved text. The page behind it is darkened |
| **Note** | one line above the message field for 4 seconds: "Dictation: English" |
| **Popup over other programs** | drawn by `mako`: two lines and a border in the colour of the level. It cannot contain buttons, so the text says "CMD+A or a tap shows it" |
| **Bar** | the present Waybar, with the number of alerts and the word "working" while a task runs |

## 6. Pages

### Home

![Home](ui/home.png)

First page after the start. From top to bottom: the most important alert, the last
conversation, five programs, one line about the device, message field.

- Without an alert and a conversation the programs move up. Nothing is shown in their place.
- The programs are those used most; Files is always the first.
- While Gemma starts, the last line says "Gemma is starting". Text can already be typed.

### Chat

| An answer from Gemma, without a network | An approval | A task that is running |
|---|---|---|
| ![Answer](ui/answer.png) | ![Approval](ui/chat.png) | ![Working](ui/working.png) |

- The title is the first question, shortened, or a short title from the model.
- New text scrolls the page only if the end was visible before.
- An empty chat shows only the message field.
- Notes such as "no network", "limit of the plan reached until 18:00" or "sign in with
  `claude` in the terminal" appear as a step with an amber sign, not as an answer.

### Details

![Details](ui/details.png)

Opened with `D` on an approval, or `Enter` on a step. Shows the complete command and output,
or the old and new lines of a file. Removed lines have a red background and `-`, new lines a
green one and `+`. `↑/↓` scroll, `←/→` change the file if there are several. The buttons are
the same as on the card.

### Listening

![Listening](ui/listening.png)

The microphone does not have a page of its own; the field grows on the page where the owner
is. Recognised text appears above the time. While the last piece is recognised, the line
says "writing down".

### Actions

![Actions](ui/actions.png)

Field at the top, results in groups: actions, programs, files, conversations, send as a
message. Each group shows at most four results. With an empty field: all actions in the
groups Conversation, Voice, Pages, Device, with keys.

### Conversations

![Conversations](ui/conversations.png)

Newest first. The dot shows which model wrote the last answer. Typing searches titles and
texts. The first `Delete` changes the row to "Press Delete again".

### Files

| Two panels with a plan | One panel | More functions |
|---|---|---|
| ![Files](ui/files.png) | ![One panel](ui/files-wide.png) | ![More](ui/more.png) |

- The active panel has a blue border; its path is semibold and shows what is marked. The other
  one shows the free space.
- Folders first, semibold. Marked files are amber and their number is in the path line, so the
  colour is not the only sign.
- Long names are shortened in the middle, so that the ending stays visible.
- The plan card pushes the panels up; it does not cover them.
- During a copy the plan card shows progress, time and Stop.
- Empty folder: "Empty". No rights: "This folder belongs to root" with the button "Open with
  password".

### View and edit

![View](ui/view.png)

Text with coloured words for common file types. Long lines are not broken; `←/→` scroll them.
Pictures are fitted to the page. While editing, the header shows "changed" and `Ctrl+S`.

### Alerts

![Alerts](ui/alerts.png)

Present ones first, alarms above warnings, then those of the last seven days without a
button. The explanation appears under the list with the name of the model. Empty: "Nothing to
report" and the time of the last check.

### Popup over another program

![Popup](ui/popup.png)

Warnings disappear after 8 seconds, alarms after 20. An approval that waits looks the same
with an amber border.

### Log

![Log](ui/log.png)

Newest first. The second line says time, class and who allowed it. Undo appears only if it
works; otherwise the line says "cannot be undone".

### Settings and headphones

| Settings | Headphones |
|---|---|
| ![Settings](ui/settings.png) | ![Headphones](ui/headphones.png) |

One list in groups: Sound, Models, Alerts, Device. `Enter` changes a value or opens the page
behind it. Headphones uses the functions of the present Bluetooth page.

### Password

![Password](ui/password.png)

The only dialog of the program that takes a secret. It shows the command for which the
password is needed. Wrong password: the frame becomes red, the text says how many attempts
are left. The field never shows the letters.

## 7. Texts

1. Short sentences that say what happened and what can be done: "Not enough space: 300 MB are
   missing", not "Error 28".
2. Buttons are verbs: Allow, Deny, Copy, Undo.
3. The interface speaks of "Gemma" or "Local" and "Claude", not of workers or processes.
4. Numbers with units, times as 14:32, dates as 27.12.2026, "today" and "yesterday" in
   words.
5. Program texts are in one file, so that a Ukrainian interface is possible later. Actions
   has Ukrainian search words from the beginning.

## 8. Motion and sound

| Event | Sign |
|---|---|
| Something is running | turning ring in the line, nothing else |
| Change of page | none |
| Approval is waiting and OkaPi is not visible | popup and one short sound |
| Alarm | popup, sound, spoken text if headphones are connected |
| Warning | popup without sound |

GTK draws with the processor here (`GSK_RENDERER=cairo`, chosen in the prototype), so
transparency and shadows are used only in the dialog.

## 9. Building it with GTK

| Element | Widget |
|---|---|
| Pages | `Gtk.Stack` without animation |
| Chat | `Gtk.ListBox` in a `Gtk.ScrolledWindow`; every answer has its own `Gtk.TextView` with the present Markdown converter |
| Lists, panels of Files | `Gtk.ListView` with a model, so that long folders stay fast |
| Message field | `Gtk.TextView` in a frame |
| Cards, buttons, labels | `Gtk.Box`, `Gtk.Button`, `Gtk.Label` with classes of our style sheet |
| Dialog | an overlay page, not a window of its own: Sway would show it as a tab |
| Icons | symbolic icons of the system theme |

The present chat is one text field. Changing it to a list is the largest single part of
phase 1. All colours and sizes are in one CSS file.

## 10. Check of a finished page

1. It works at 512x343 and 512x368 without cut texts, also with Ukrainian texts.
2. Every action is possible with keys, and the selected element is visible at every moment.
3. States exist for: empty, loading, no network, error, very long text.
4. Colours come only from the table in section 3.
5. A picture taken on the device is compared with the drawing. Differences are corrected or
   entered here.

## 11. Open points

| # | Question | Decided in |
|---|---|---|
| 1 | Is 12.5 px readable on the device at arm's length? | phase 1, by the owner |
| 2 | Is a lighter theme needed outdoors? | after phase 1, by the owner |
| 3 | Do 21 px rows work with keys in daily use? | phase 4, by the owner |
