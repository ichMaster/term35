# OkaPi: deployment strategy

**Status:** draft of 2026-12-30, written from the accepted
[concept](CONCEPT_agent.md). Pocket Shell stays installed as described in the
[README](../README.md#pocket-shell-optional); nothing here changes it. Each section says from which phase it applies.

## 1. Rules

1. There is one device and it is in daily use. A new version must never leave it unusable.
2. Going back to the previous version takes one command and does not need a network.
3. Only committed files are installed, so that every installed version can be found in git.
4. Raspberry Pi OS stays the base and apt the source of packages. Exceptions, each in a folder
   of its own: LiteRT-LM and the Claude Agent SDK.
5. Every system file is copied before it is changed. Every change is written into
   [CHANGELOG.md](../docs/CHANGELOG.md) with the way to undo it, and the changed file is
   copied into [device/](../device/).
6. The stock desktop, SSH, the launcher and the terminal do not depend on OkaPi.
7. Passwords and sign-ins are entered by the owner on the device. They are never in the
   repository, a script or a command line.

## 2. Environments

| | Use | Difference from the real use |
|---|---|---|
| **Mac** | writing, unit and protocol tests | no GTK window, no models, no Sway |
| **Device, invisible window** | window and model tests in a second Sway without a display, from `/tmp/okapi-test` | own folders for settings, conversations and log |
| **Device, installed** | daily use | |

The test copy sets `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME` and
`XDG_RUNTIME_DIR` to temporary folders. It therefore never touches the owner's data.

## 3. What is installed

| Part | From | Phase |
|---|---|---|
| `gir1.2-gtk-4.0`, `gir1.2-adw-1`, `rhvoice` with voices | apt | installed |
| LiteRT-LM and the Gemma model | PyPI and Hugging Face, `~/llm` | installed |
| Claude Agent SDK with Claude Code | PyPI, `~/claude-sdk/venv` | 0 |
| `ripgrep` | apt, only if the one in Claude Code does not start | 0 |
| `fonts-inter` | apt | 1 |
| `git`, `gh` | apt | 3 |
| `mako-notifier`, `libnotify-bin` | apt | 5 |

Versions of the SDK and of LiteRT-LM are written into a file per environment
(`requirements/claude.txt`, `requirements/gemma.txt`), so that an installation can be
repeated exactly.

## 4. Folders

```
~/okapi/
  releases/2027-01-15-1a2b3c4/    one folder for each version: date and commit
  releases/2027-01-22-5d6e7f8/
  current -> releases/2027-01-22-5d6e7f8
~/claude-sdk/venv/                Python environment of the Claude worker
~/llm/                            LiteRT-LM and the model, as today
```

Data is never in the folder of a version. Its places are listed in
[Architecture.md](Architecture.md#8-files-on-the-device). The last three versions are kept.

## 5. Installing a version

From phase 1, with the script `tools/deploy.sh` on the Mac. It stops at the first step that
fails.

1. The working tree has no uncommitted changes in the program, and the unit tests pass.
2. `git archive` writes the program into a new folder under `releases/`. The checksums are
   compared.
3. The tests run on the device from the new folder, including the window tests of the changed
   pages.
4. The link `current` is changed in one operation.
5. The window is asked to end. If a task is running, the script waits and says so. OkaPi starts
   again from the new folder.
6. **Short check,** about one minute:

   | Check | Expected |
   |---|---|
   | version in Settings, Device | the new commit |
   | window appears and takes text | under 2 s |
   | one question to Gemma | an answer |
   | one question to Claude (from phase 2) | an answer |
   | monitor (from phase 5) | running, last value under a minute old |
   | log files | no new error |
7. The change log gets an entry with date, commit and result.

If step 6 fails, the script changes the link back and starts the old version.

**Changes of data.** New versions may add fields to settings, conversations and logs, but do
not rename or remove any. A previous version can therefore still read them. If this is not
possible once, a copy of the folder is made first and the change log says so.

**Pocket Shell stays.** `~/pocket-shell`, its menu entry, settings and conversations are not
changed by any version of OkaPi; Voice Demo keeps using that folder. OkaPi gets its own menu
entry and a copy of the conversations. `tools/deploy.sh` compares the checksums of
`~/pocket-shell` before and after. Both programs use the model in `~/llm`. Open at the same
time they would load it twice, up to 1.6 GB each, so OkaPi checks this before it starts Gemma
and says that Pocket Shell is open.

## 6. Start with the device

From phase 7. Until then OkaPi is started from the launcher or with `CMD+A`.

1. After power-on the present way stays: login on the first console, `~/.profile`, Sway.
2. In the Sway configuration `exec $menu` is replaced by `exec ~/okapi/current/start.sh`.
3. `start.sh` starts OkaPi and waits for its end:

   | End of the program | Reaction |
   |---|---|
   | closed by the owner | the launcher opens; `CMD+A` starts OkaPi again |
   | error | start again, at most three times within a minute |
   | third error within a minute | the launcher opens with a line that names the log file |

4. `start.sh` is a shell script of a few lines without any dependency on the program, so that
   an error in a new version cannot prevent the launcher.

**Before the change** the previous Sway configuration is copied. The test runs first in the
invisible Sway, then once on the real display with SSH open as a second way in.

## 7. Monitor as a service

From phase 5. The file `~/.config/systemd/user/okapi-monitor.service` starts
`python3 -m okapi.monitor` from `current`, restarts it after an error, and limits its memory
to 60 MB. It does not need root. `systemctl --user status okapi-monitor` shows its state.

## 8. Sign-ins

Done once by the owner, on the device:

| What | How | Phase |
|---|---|---|
| Claude | `claude` in the terminal, with the owner's plan. The program is the one inside the SDK, linked to `~/.local/bin/claude` | 0 |
| GitHub | `gh auth login` in the terminal | 3 |

OkaPi only checks whether a sign-in exists and names the command if it does not.

## 9. sudo

In phase 3 the file `/etc/sudoers.d/020-apt-nopasswd` is removed after the password dialog
has passed its tests. Order: copy the file, check with an open root shell that the dialog
works, remove the file, check again with a new session. To undo, the copy is put back.

## 10. Updates

| What | When | How |
|---|---|---|
| OkaPi | at the end of a phase, or for an error | section 5 |
| Raspberry Pi OS | when the owner decides; the monitor reports security updates | `apt`, through OkaPi from phase 3 |
| SDK with Claude Code | not automatic, about once a month or when something needs it | a new environment next to the old one, the tests after an update from [Testing.md](Testing.md#7-when-the-tests-run), then a changed link |
| Gemma model, LiteRT-LM | only for a reason | the same |

The automatic update of Claude Code is switched off, because it would change a tested version
without a test.

## 11. Going back

| Situation | Way |
|---|---|
| New version has an error | `~/okapi/current/tools/back.sh`: changes the link to the previous version and starts it |
| OkaPi does not start | launcher or terminal, or SSH; then as above |
| Change of the system by OkaPi | Undo in the log, or the copies in `~/.local/state/okapi/backup/` |
| Sway does not start | SSH; the copy of the configuration; or the stock desktop with `sudo systemctl set-default graphical.target` |
| The card is damaged | the previous card (section 12), or the backup (section 13) |

## 12. Larger SD card

Before phase 2, when the owner has the card: 64 GB or more, class A2. Two ways:

| | New installation (proposed) | Copy of the whole card |
|---|---|---|
| Steps | Raspberry Pi OS with Raspberry Pi Imager, the installation from the README, then data from the old card | image on the Mac, write it to the new card, enlarge the file system |
| Advantage | tests the installation steps, which is the open part of gate G8 | everything is exactly as before |
| Disadvantage | settings missing in the README have to be found and added | nothing is tested; the image contains keys and sign-ins |

With both ways the **old card stays unchanged** until the owner has used the new one for two
weeks. If something fails, the old card is put back and the device is as before.

Data to take over: `~/.local/share/pocket-shell` or `okapi`, `~/.config`, `~/llm/models`,
`~/.ssh/authorized_keys`, own documents. The owner signs in to Claude and GitHub again.
Speed and free space are measured before and after.

## 13. Backup

1. Before every phase: conversations, settings, `~/.config` and the state folder are copied to
   the Mac, with the rights kept.
2. The copy contains private conversations. It is stored outside the repository.
3. One file is read back from each copy to check it.

## 14. Other people

The repository is public. The README explains the installation, with these differences:

1. **Sign-in:** Anthropic's
   [terms](https://code.claude.com/docs/en/legal-and-compliance) allow the plan for "ordinary,
   individual usage of Claude Code and the Agent SDK" and forbid developers to offer this
   sign-in to other people. The instructions therefore tell others to use an API key of their
   own.
2. **Paths:** nothing in the program refers to the user name `ich`; `start.sh` and the service
   use the home directory.
3. **Without Claude** the program works with Gemma alone.
4. The instructions name the device and system version they were tested with. There is no
   package and no promise of support.

## 15. Removing OkaPi

1. Put `exec $menu` back into the Sway configuration.
2. `systemctl --user disable --now okapi-monitor`, remove its file.
3. Remove `~/okapi` and `~/claude-sdk`. Settings, conversations and the log are in the three
   `okapi` folders and are removed only if the owner wants it.
