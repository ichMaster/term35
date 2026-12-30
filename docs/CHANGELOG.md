# CHANGELOG — PocketTerm35 Sway migration

Every change made to the device, with its reversal. Host: `ich@PocketTerm35`
(address in the untracked `term35-connect.txt`). Newest entries last within each date.

Format: what changed, why, how to undo it.

## Progress

Gates are defined in `specifications/CLAUDE_CODE_BRIEF_pocketterm35_sway.md`. Status checked
against the device on 2026-12-26; G5, G6, G7 and G9 on 2026-12-29.

| Gate | Status | What is done / what is left |
|---|---|---|
| G0 Baseline | **done** | backups in `~/sway-migration-backup/` |
| G1 Reconnaissance | **done** | recorded in `G1_FINDINGS.md` |
| G2 Packages | **done** | all from apt; `wofi` replaces `nwg-drawer` |
| G3 Boot path | **done** | boots to Sway on tty1; SSH survives a reboot |
| G4 Sway configuration | **done** | every gate check passed |
| G5 Waybar | **done** | workspaces, clock, keyboard layout, Wi-Fi |
| G6 Launcher | **done** | two-column grid, opened by `$mod+d` or the `apps` button in the bar |
| G7 Revert | **done** | both directions run on the device |
| G8 Documentation | partial | done: `CHANGELOG.md`, `KEYBINDINGS.md`. `README.md` (first version). Left: run the install steps on a fresh card, final review |
| G9 Battery | **closed** | not possible: the device reports no battery level to the system |

Pocket Shell (`specifications/VISION_pocket_shell.md`): all five prototype phases are done; the owner's
check on the device is left.

## 2026-09-09

### Workstation SSH key added to the device

- **Change:** appended the workstation's `id_ed25519` public key to
  `~/.ssh/authorized_keys`.
- **Why:** the device's password had to be reset after the SD card was
  reflashed; key auth removes the password from every subsequent command.
- **Reverse:** delete that line from `~/.ssh/authorized_keys`.
- **Backup:** none needed — the file did not exist before.

### `i2c-tools` installed (G1 diagnostics)

- **Change:** `sudo apt-get install -y i2c-tools`.
- **Why:** to scan the I2C buses for a battery fuel gauge. Result: none found —
  `i2c-1` holds only the Goodix touchscreen at `0x5d`, buses 13/14 are HDMI DDC.
- **Reverse:** nothing to undo — see the correction.
- **Backup:** not applicable.
- **Correction, 2026-12-26:** the package was already part of the flashed image,
  so this command installed nothing. Its dpkg file list is dated 2026-06-18, the
  same as the other stock packages, and the apt and dpkg logs hold no install
  record. Do not remove it when rolling back.

### Temporary diagnostic files removed

- `/tmp/keys.log` and `/tmp/apt-i2c.log` were created during input capture and
  deleted afterwards. No trace left.

### Passwordless sudo for apt and dpkg

- **Change:** created `/etc/sudoers.d/020-apt-nopasswd`, mode `0440`, owner
  `root:root`:

  ```
  ich ALL=(root) NOPASSWD: /usr/bin/apt-get, /usr/bin/apt, /usr/bin/dpkg
  ```

- **Why:** package installation over SSH otherwise prompts for a password on
  every call.
- **Method:** written to `/tmp` first, validated with `visudo -cf`, and only
  then installed with `install -m 0440`. A malformed file in `sudoers.d`
  disables sudo entirely, so validation preceded installation. Full
  `visudo -c` passed afterwards.
- **Scope, verified with the credential cache cleared (`sudo -k`):**

  | Command | Result |
  |---|---|
  | `sudo -n apt-get --version` | works |
  | `sudo -n dpkg --version` | works |
  | `sudo -n whoami` | `sudo: a password is required` |
  | `sudo -n rm --version` | `sudo: a password is required` |

- **Note:** passwordless `apt` is effectively root-equivalent, since packages
  can run arbitrary maintainer scripts. It is narrower than `NOPASSWD: ALL`,
  but it is not a weak permission.
- **Reverse:** `sudo rm /etc/sudoers.d/020-apt-nopasswd`.
- **Backup:** none needed — new file, nothing overwritten. No pre-existing
  NOPASSWD rule for `ich` was present.

### G2 — Sway stack installed (done)

- **Change:** `sudo apt-get install -y sway waybar foot wl-clipboard wofi wev`
- **Why:** the packages required by the brief. `wofi` substitutes for
  `nwg-drawer`, which is not in the Trixie repository (decided at G1).
- **Dry run first:** `apt-get install -s` showed 17 new packages and, critically,
  **nothing to be removed** — confirmed before committing.
- **Installed versions:**

  | Package | Version |
  |---|---|
  | sway | 1.10.1-2+rpt1 |
  | waybar | 0.12.0-1 |
  | wofi | 1.4.1-1+b2 |
  | foot | 1.21.0-2 |
  | wl-clipboard | 2.2.1-2 |
  | wev | 1.0.0-3+b1 |

- **What each package does:**

  | Package | What it does | Use on this device |
  |---|---|---|
  | sway | Wayland compositor and window manager: draws application windows on the display, decides their size and position, receives keyboard and touch input and passes it to the focused window | the whole graphical session; started from `~/.profile` on tty1, configured in `~/.config/sway/config` |
  | waybar | status bar: a separate program that draws a strip along one screen edge with workspaces, clock, network state and similar | bar at the bottom of the screen, configured in `~/.config/waybar/` (G5) |
  | wofi | application launcher: reads the installed `.desktop` files, shows them as a searchable list and starts the selected one | opened and closed with `$mod+d` |
  | foot | terminal emulator for Wayland: opens a window that runs a shell | opened with `$mod+Return`, configured in `~/.config/foot/foot.ini` |
  | wl-clipboard | two commands: `wl-copy` puts text from a command or file on the clipboard, `wl-paste` prints the clipboard contents | for use in the terminal and in scripts; no config here calls it |
  | wev | diagnostic tool: opens a window and prints every keyboard, pointer and touch event that window receives, with key names | run by hand to find the key name for a Sway binding; not needed for normal operation |

  Already present: grim 1.4.0, slurp 1.5.0, network-manager 1.52.1.

  Pulled in as dependencies: `libutf8proc3 libfcft4t64 libjsoncpp26
  libmpdclient2t64 libplayerctl2 libsndio7.0 libspdlog1.15 libwlroots-0.18
  swaybg wmenu`.

- **All from apt. Nothing built from source.**
- **Reverse:** `sudo apt-get remove sway waybar foot wl-clipboard wofi wev`
  followed by `sudo apt-get autoremove`.

#### Side effect noticed and investigated — no action taken

Installing waybar and foot created systemd **user** unit links:

```
/etc/systemd/user/graphical-session.target.wants/waybar.service
/etc/systemd/user/graphical-session.target.wants/foot-server.{service,socket}
```

`waybar.service` is `enabled`, which raised the question of whether a bar would
now appear over the stock desktop and spoil the fallback. Checked rather than
assumed:

- `systemctl --user is-active graphical-session.target` → **inactive**
- `systemctl --user list-dependencies --reverse graphical-session.target` →
  nothing pulls it

labwc on this image never activates `graphical-session.target`, so the unit
stays dormant and **the stock desktop is unaffected**. No change was made.

**Carry forward to G5:** if the Sway session does activate
`graphical-session.target`, `waybar.service` would start on its own and collide
with a `exec waybar` line in the Sway config, giving two bars. Check for this
when configuring Waybar; the fix is `systemctl --user mask waybar.service`
(user-level, reversible, and it does not prevent launching the binary directly).

### G0 — Baseline captured and backups taken (done)

- **Backup location on device:** `~/sway-migration-backup/`
- **Contents:** `baseline.txt` (state snapshot), `.profile`, `.bashrc`,
  `etc/autologin.conf`, `etc/lightdm.conf`
- **Baseline recorded:**

  | Item | Value before changes |
  |---|---|
  | `default.target` | `graphical.target` |
  | lightdm | enabled / active |
  | ssh | enabled / active |
  | tty1 autologin | **already configured** — `agetty --autologin ich` |

  Autologin for `ich` on tty1 was already present in the flashed image, so
  Task 3's autologin half needed no change.

- No sway/waybar/wofi/foot config directories existed beforehand.

### G3 — Boot path switched to console + Sway on tty1 (done)

#### Guarded Sway launch added to `~/.profile`

- **Change:** appended a block that starts Sway on the physical console only.
- **The hazard this guards against:** `~/.profile` is read by **SSH logins too**.
  An unguarded `sway` line would try to start a compositor on every remote
  login and break usable SSH access — the one lifeline to this device.
- **Guard:** `[ -z "$WAYLAND_DISPLAY" ] && [ "$XDG_VTNR" = "1" ] &&
  [ "$(tty)" = "/dev/tty1" ]`. `XDG_VTNR` is set by PAM for console logins and
  unset over SSH.
- **Deliberately not `exec sway`:** on failure this drops to a normal shell on
  tty1 rather than exiting the login shell, which would make agetty respawn in
  a loop. Failures are logged to `~/sway.log`.
- **Verified before rebooting** with an interactive login shell over SSH:

  ```
  XDG_VTNR=[]            tty=/dev/pts/1
  sway_not_started_good
  ```

- **Reverse:** delete the marked block (backup at
  `~/sway-migration-backup/.profile`).

#### Bootstrap Sway config written

- **Change:** created `~/.config/sway/config` — minimal but usable: output
  `HDMI-A-1` at 640x480 scale 1, touch mapped to the output, `default_border
  none`, and bindings for terminal / launcher / kill / exit / workspace
  switching. Validated with no parse errors.
- **Why every binding is duplicated on Alt:** it is not yet confirmed that the
  67-key keyboard has a Super key. Had `Mod4` been the only modifier and the key
  turned out to be absent, the first Sway boot would have been a screen with no
  way to open anything.
- Waybar is deliberately not launched from it yet (that is G5), and no
  brightness/volume bindings exist (G1 established they never reach the host).
- **Reverse:** `rm -rf ~/.config/sway`.

#### Default boot target changed

- **Change:** `sudo systemctl set-default multi-user.target`
  (was `graphical.target`).
- **Effect:** lightdm no longer starts, because `graphical.target` is no longer
  reached. lightdm remains **installed and enabled** — the stock desktop is
  intact as a fallback, not removed.
- **Reverse (single step, from console or SSH):**
  `sudo systemctl set-default graphical.target && sudo reboot`

#### Reboot and G3 gate verification — PASSED

Rebooted 05:03:35; SSH returned in ~10 s.

| Gate item (priority order) | Result |
|---|---|
| **1. SSH still works after reboot** | yes — the lifeline held |
| **2. Console autologin; Sway on tty1 only** | yes — `sway` PID 1344 + `swaybg`, session on `tty1`/`seat0` |
| **3. Stock desktop still installed and selectable** | yes — lightdm `enabled`, merely `inactive` |

Verified further over the Sway IPC socket: `HDMI-A-1` active at 640x480@75 Hz,
scale 1.0, and the `Goodix Capacitive TouchScreen` present with an identity
calibration matrix. A `foot` terminal launched full-screen with no borders,
confirmed by screenshot (`grim`, 640x480, nothing clipped).

One log line was investigated and dismissed:
`Could not find config for output HDMI-A-1` comes from **swaybg**, which simply
has no wallpaper configured. Sway's own output configuration applied correctly.
The `EGL_BAD_PARAMETER` lines from `eglQueryDeviceStringEXT` are the usual
harmless noise on Pi hardware.

**Carried into G4:** at `scale 1` the text is small for a 3.5-inch panel. The
product vision calls for scale 1.25-1.5 (an effective width of ~430-510 px);
this is where that gets set and checked.

### G4 — Sway configuration (done)

Backup of the bootstrap config: `~/sway-migration-backup/config.bootstrap`.

#### `~/.config/sway/config` — full configuration

| Setting | Value | Reason |
|---|---|---|
| `output HDMI-A-1` | `640x480 scale 1.25` | effective 512x384; vision asks for ~430-510 px effective width |
| `input type:touch` | `map_to_output HDMI-A-1` | without it taps drift at the corners |
| borders | `default_border none`, `hide_edge_borders both` | one thing on screen |
| `$mod` | `Mod4` | the **CMD** key — confirmed working on this unit |
| workspace layout | `tabbed` | see below |

**Modifier decision.** The bootstrap config duplicated every binding on Alt
because it was unknown whether this keyboard had a Super key. It does: the
firmware matrix lists `Keycode.WINDOWS` in the bottom row, and the physical key
is labelled **CMD**. `Super+Return` was confirmed working on the device, so the
Alt duplicates were dropped — Alt as a compositor modifier would have stolen
`Alt+key` from the shell, vim and tmux on a device built for terminal work.
A `caps:super` fallback is documented in the config for units without the key.

**Layout decision — `for_window fullscreen enable` tried and rejected.**
It only fullscreens the *new* window and leaves earlier ones tiled underneath.
With three terminals open the tree showed:

```
foot: 171x384 at 0,0       <- hidden split
foot: 171x384 at 171,0     <- hidden split
foot: 512x384 at 0,0       fullscreen=1
```

Two 171 px columns were sitting behind the fullscreen window and would have
reappeared the moment it was closed — a screen split, which the brief forbids.
Replaced with `workspace_layout tabbed`, which makes splitting structurally
impossible. Re-tested with three terminals:

```
foot: 512x359 at 0,25
foot: 512x359 at 0,25
foot: 512x359 at 0,25
```

Identical geometry, stacked as tabs; the 25 px is the tab bar. `$mod+f` still
hides it when a window needs the full 384 px.

**No brightness/volume bindings** — G1 established the RP2040 never sends those
key codes to the host. The reference mapping is recorded in the config comments.

#### `~/.config/foot/foot.ini` — terminal font

Created because the text was reported unreadable at the default 8 pt on a
3.5-inch panel. `dpi-aware=no`, 5000-line scrollback, matching dark colours.

- **Reverse:** `rm -rf ~/.config/foot`; restore Sway config from
  `~/sway-migration-backup/config.bootstrap`.

#### Focus navigation and launcher — two defects found in testing

**Defect 1: no way to move focus between open applications.**
The config bound `$mod+Left/Right` to `workspace next/prev`, but with
`workspace_layout tabbed` every application is a tab in the *same* workspace.
`workspace next` only cycles workspaces that already exist, so with a single
workspace it silently did nothing — and nothing was bound to move focus between
tabs at all. Rebound:

| Binding | Action |
|---|---|
| `$mod+Left` / `$mod+Right` | `focus left` / `focus right` — between tabs |
| `$mod+Tab` / `$mod+Shift+Tab` | `focus next` / `focus prev` |
| `$mod+Shift+Left/Right` | workspace prev/next |
| `$mod+1..4` | go to workspace |
| `$mod+Shift+1..4` | move window to workspace |

**Defect 2: the launcher took the keyboard hostage.**
Diagnosis found **three** `wofi --show drun` processes alive at once, plus
leftover `rpcc`, `sudopwd` and `galculator` dialogs. wofi is a layer-shell
surface holding an **exclusive keyboard grab**; with instances stacked, the Sway
tree reported `seat0 focus = 0` — no window focused, no binding firing. This,
not the bindings, was the real cause of "I cannot move focus to the running
applications".

Root cause: every `$mod+d` spawned a new instance, and this keyboard has **no
dedicated Escape key** (Escape is `Fn+Q`), so dismissing wofi the usual way was
impractical and instances accumulated.

Fix — the launcher is now a toggle:

```
bindsym $mod+d exec pkill -x wofi || wofi --show drun
```

`pkill -x` fails when nothing was running, so `||` starts it; pressing `$mod+d`
again closes it. No Escape required.

Stray processes were killed. Note for later gates: any UI that can only be
dismissed with Escape is a usability trap on this hardware.

#### Touch calibration — a wrong diagnosis, applied and reverted

**Outcome: no change. Touch is as it shipped, and it works.**

What happened, because the mistake is instructive:

`libinput debug-events` on the raw Goodix device (event7) was used to measure
four-corner taps. Three consecutive runs agreed exactly — tapping physical LT,
RT, RB, LB produced device coordinates reading right-top, right-bottom,
left-bottom, left-top:

| Physical corner tapped | Raw device reported |
|---|---|
| left-top | (610, 34) |
| right-top | (593, 440) |
| right-bottom | (50, 455) |
| left-bottom | (47, 52) |

That is a consistent 90-degree clockwise offset, and a
`calibration_matrix 0 1 0 -1 0 1` was derived from it and applied. The device
owner then reported that taps stopped working inside applications and on the
tab bar — **touch had been correct before the change.** The matrix was removed;
`swaymsg -t get_inputs` confirms the identity matrix `[1,0,0,0,1,0]` is back.

**Why the reasoning was wrong.** Raw `libinput debug-events` output reports
coordinates in the panel's own orientation. It is not what applications
receive: the compositor stack already transformed them correctly. The numbers
were real, but they were not evidence about the user's experience, and the
matrix added a second rotation on top of a correct one.

**Rule for the rest of this project:** verify input behaviour by interacting
with real UI elements, not by reading device-level coordinates. A measurement
that disagrees with what the user sees on screen is a measurement of the wrong
thing.

The `type:touch` block in the Sway config carries a comment warning against
re-adding a calibration matrix, so this is not repeated.

#### Fullscreen escape hatch added

Reported: entering fullscreen in Chromium appeared to hang the whole device.

Investigated while it was happening — **Sway had not hung.** IPC answered
normally, load average was 0.19, and no window was in fullscreen by the time it
was checked. Chromium had exited.

Tested the same path with Firefox to see whether the problem was general:

```
firefox: 512x384  fullscreen_mode=1   <- tab bar gone, 359 -> 384 px
IPC RESPONSIVE
swaymsg fullscreen disable -> fullscreen_mode=0
```

Sway's fullscreen handling is sound; the device owner's conclusion that this is
a Chromium-on-Wayland bug matches the evidence.

The usability trap remains regardless of whose bug it is: a fullscreen client
hides its own chrome *and* the Sway tab bar, and on this keyboard both usual
exits live on the Fn layer — F11 is `Fn+O`, Escape is `Fn+Q`. The screen looks
frozen when it is merely covered, with no discoverable way back.

Added a guaranteed escape:

```
bindsym $mod+Shift+f fullscreen disable
```

`fullscreen disable` exits regardless of whether Sway or the application
requested fullscreen. This is the same class of problem as the launcher that
could not be dismissed — on this hardware, any state without a visible exit is
a trap.

#### Tab switching was dead while fullscreen

Reported: with the tab bar hidden via `$mod+f`, `$mod+Left/Right` no longer
switched tabs.

Measured, not guessed. With Firefox fullscreen, running `focus left`:

```
before:  firefox  fs=1  focused=True
after:   firefox  fs=0  focused=True    <- fullscreen exited, focus did NOT move
```

Sway spends the first `focus left/right` on leaving fullscreen and moves focus
nowhere. Because the tab bar is hidden in fullscreen there was no visual
feedback either, so the key appeared dead.

Fixed by chaining both commands into each navigation binding:

```
bindsym $mod+Right fullscreen disable; focus right
bindsym $mod+Left  fullscreen disable; focus left
bindsym $mod+Tab   fullscreen disable; focus next
bindsym $mod+Shift+Tab fullscreen disable; focus prev
```

Verified in both states:

| Starting state | Result of one press |
|---|---|
| fullscreen | leaves fullscreen **and** switches tab (`firefox` -> `galculator`) |
| normal | `fullscreen disable` is a no-op, focus moves (`galculator` -> `xarchiver`) |

#### Terminal font

Set to `monospace:size=14`, reported readable on the device, then reduced to
`monospace:size=11` on request to fit more columns.

#### G4 gate status

| Check | Status |
|---|---|
| Output 640x480, correct orientation | passed — scale 1.25 applied, verified over IPC |
| Window opens full-screen, no borders | passed — 512x359 tabbed, verified by screenshot |
| `grim` full-size capture, nothing clipped | passed |
| Every bound key fires | **passed** — `Super+Return`, `$mod+d` toggle (open/close), and `$mod+Left/Right` tab focus all confirmed on the device |
| Font readable at arm's length | **passed** — confirmed readable at size 14, then reduced to 11 on request |
| **Touch lands correctly at the corners** | **passed** — works as shipped with `map_to_output` alone; a calibration matrix was wrongly added and reverted (see above) |

### Desktop autologin found disabled in `lightdm.conf`

Recorded on 2026-12-26 from the state of the device; it was not logged when it
happened.

- **Change:** `/etc/lightdm/lightdm.conf` line 120 went from `autologin-user=ich`
  to `#autologin-user=`. File dated 2026-09-09 13:46.
- **Why:** not recorded. `autologin.conf` for tty1 carries the same timestamp with
  unchanged content, which would fit a `raspi-config` autologin change, but this
  is not confirmed.
- **Effect:** after a revert to the stock desktop, lightdm should stop at its
  login screen instead of opening the desktop directly. Confirmed at G7.
- **Reverse:**
  `sudo cp ~/sway-migration-backup/etc/lightdm.conf /etc/lightdm/lightdm.conf`
- **Backup:** `~/sway-migration-backup/etc/lightdm.conf`, taken at G0.

## 2026-09-12

The entries for 2026-09-12 and 2026-09-13 were added on 2026-12-26, from the apt
history, the backup files on the device, and the notes of the H11 and H11V
projects, which made most of these changes.

### `mc` installed

- **Change:** `sudo apt install mc` (4.8.33; pulls in `mc-data`).
- **Why:** not recorded.
- **Reverse:** `sudo apt-get remove mc mc-data`.

### `mesa-utils` and `wayland-utils` installed

- **Change:** `sudo apt-get install -y mesa-utils wayland-utils`, as two separate
  commands (9.0.0-2 and 1.2.0-2; the first pulls in `mesa-utils-bin`).
- **Why:** they provide `eglinfo` and `wayland-info`, which show which renderer
  is in use. Installed minutes before the GPU fix below.
- **Reverse:** `sudo apt-get remove mesa-utils mesa-utils-bin wayland-utils`.

### GPU rendering enabled for applications under Sway

- **Change:** added one line to the Sway launch block in `~/.profile`:

  ```sh
  export WLR_RENDER_DRM_DEVICE=/dev/dri/renderD128
  ```

- **Why:** the Pi 5 has separate devices for rendering (`v3d`, `card0` /
  `renderD128`) and display (`vc4`, `card1`). Without this line wlroots gave
  clients `card1`, which cannot render, and every OpenGL application fell back
  to `llvmpipe` software rendering without an error.
- **Measured in the H11 project:** mean frame time 11.1 ms before, 2.86 ms after;
  process CPU about 110% before, about 25% after.
- **Verified 2026-12-26:** the running `sway` process has the variable set, and
  `eglinfo` reports `V3D 7.1.7.0`.
- **Reverse:** `cp ~/.profile.bak-gpu ~/.profile`, then reboot.
- **Backup:** `~/.profile.bak-gpu`. The G0 copy in `~/sway-migration-backup/`
  is older and does not contain the Sway launch block.

## 2026-09-13

### `luanti` and `luanti-server` installed

- **Change:** `sudo apt-get install -y luanti luanti-server` (5.10.0, plus nine
  dependencies).
- **Why:** engine for the H11V game; not needed by this project.
- **Side effect handled:** the package enabled `luanti-server.service`, which
  would start a server at every boot. It was disabled and stopped. Verified
  2026-12-26: `disabled`, `inactive`.
- **Reverse:** `sudo apt-get remove luanti luanti-server`, then
  `sudo apt-get autoremove`.

### `wtype` installed

- **Change:** `sudo apt-get install -y wtype` (0.4-3).
- **Why:** sends key presses from scripts; used by the H11V measurement tools.
- **Reverse:** `sudo apt-get remove wtype`.

### Screenshot key moved from `Print` to `$mod+Print`

- **Change:** in `~/.config/sway/config`, `bindsym Print exec grim ...` became
  `bindsym $mod+Print exec grim ...`.
- **Why:** H11V uses `Print` in the game. Sway took the key first, so the game
  never received it and each press saved a screenshot: 106 files, now in
  `~/screenshots-old`.
- **Note:** Sway does not re-read its config when the file changes. Run
  `swaymsg reload`, then confirm with `swaymsg -t get_config`.
- **Reverse:** `cp ~/.config/sway/config.bak-h11v ~/.config/sway/config &&
  swaymsg reload`.
- **Backup:** `~/.config/sway/config.bak-h11v`.

### Files belonging to other projects

`~/h11/`, `~/h11v/` and the menu entries `h11.desktop` and `h11v.desktop` in
`~/.local/share/applications/` belong to H11 and H11V. They are listed so that
they are not mistaken for part of this setup.

## 2026-12-27

### Local language model: Gemma 4 E2B with LiteRT-LM

- **Change:** created `~/llm/` on the device:

  | Path | Contents | Size |
  |---|---|---|
  | `~/llm/venv/` | Python virtual environment with `litert-lm` 0.21.0 from pip | 166 MB |
  | `~/llm/models/` | `gemma-4-E2B-it.litertlm` (2.5 GB) and cache files LiteRT-LM writes next to it | 3.4 GB |
  | `~/llm/test_uk.py` | test script: five questions in Ukrainian, prints speed and memory | 3 KB |

- **Why:** requested by the device owner, to have a language model that works
  without a network connection. Not part of the brief or the vision.
- **Exception to the apt-only rule, approved by the owner:** neither `ollama` nor
  `llama.cpp` is in the device's apt sources. Nothing was installed system-wide
  and no service was added; the model uses memory only while it runs.
- **Source:** Hugging Face `litert-community/gemma-4-E2B-it-litert-lm`, commit
  `c6a1202`, Apache 2.0, no account needed. SHA-256 checked on the device:
  `3bbd6af6e175fec302cf1a0ebbbf13a0dd15a446215e20abec980042d9f27415`.
- **Run it:**

  ```bash
  ~/llm/venv/bin/litert-lm run ~/llm/models/gemma-4-E2B-it.litertlm --backend cpu
  ```

- **Reverse:** `rm -rf ~/llm`.
- **Backup:** none needed — new directory.

**Speed**, `litert-lm benchmark`, CPU, 256-token prompt, 64 generated tokens, one
run each:

| Threads | Prompt processing | Generation |
|---|---|---|
| 2 | 80 tokens/s | 7.8 tokens/s |
| 3 | 106 tokens/s | 8.6 tokens/s |
| 4 | 121 tokens/s | 8.5 tokens/s |

In the five Ukrainian questions (4 threads, answers up to 110 tokens) generation
ran at 9.4-9.8 tokens/s and the first token came after about 1 s.

**Memory and temperature:** peak 1583 MB for the process, of which 1295 MB is the
model file mapped from disk. Highest temperature seen 73 C with the fan running;
`vcgencmd get_throttled` stayed at `0x0`. Longer continuous load was not tested.

**Ukrainian:** answers are understandable and mostly correct. A sentence with
three typical errors was corrected fully. Faults seen: the river name written as
"Днепр" instead of "Дніпро", an unnatural phrase in one translation variant, and
imprecise technical explanations. Five questions are a spot check, not a
quality evaluation.

**Disk space:** 2.0 GB of 14 GB is left on the card. About 320 MB of the cache is
for image and audio input; it appeared after the command-line run and can be
deleted, but that command will probably create it again.

## 2026-12-29

### Local model chat added to the application menu

- **Change:** two new files on the device:

  | File | Purpose |
  |---|---|
  | `~/.local/share/applications/llm-chat.desktop` | the "LLM Chat" entry shown by `wofi` (`$mod+d`) |
  | `~/llm/chat.sh` | opens the chat in its own `foot` window, app id `llm-chat` |

- **Why:** requested by the device owner, to start the chat without typing the
  command.
- **One copy only:** if the chat is already open, the entry switches to it. Two
  copies of the model would take about 3 GB of the 4 GB of memory.
- **Slow first answer:** LiteRT-LM reads the weights from the SD card only when
  the first question arrives, and this card reads about 24 MB/s. Measured for a
  one-word answer, program start included: 46 s with nothing cached, 2.5 s with
  the files already in memory. `chat.sh` therefore reads the main weights file in
  the background as soon as the window opens, and prints a notice.
- **Keys:** `Enter` sends, `Ctrl+J` starts a new line. `Ctrl+C` stops an answer,
  clears the typed text, or closes the chat when the line is empty.
- **Verified on the device:** found and started from `wofi`; a second launch kept
  one window; a question in Ukrainian was answered; `Ctrl+C` closed the window and
  ended the process. Peak memory 1470 MB.
- **Known limit at that point:** Sway had only the US keyboard layout, so the test
  question was sent with `wtype`. Resolved the same day, see the next entry.
- **Reverse:**
  `rm ~/.local/share/applications/llm-chat.desktop ~/llm/chat.sh`. The chat also
  keeps typed questions in `~/.litert-lm/history`, so a full removal of the model
  is now `rm -rf ~/llm ~/.litert-lm` plus the `.desktop` file.
- **Backup:** none needed — new files.

### Ukrainian keyboard layout, switched with Alt+Shift

- **Change** in `~/.config/sway/config`:
  1. `xkb_layout us,ua` and `xkb_options grp:alt_shift_toggle` in the
     `input "type:keyboard"` block. English is active after start.
  2. `--to-code` added to the six bindings that use a letter: `$mod+d`, `$mod+q`,
     `$mod+f`, `$mod+Shift+f`, `$mod+Shift+c`, `$mod+Shift+e`.
- **Why the second part:** without the flag Sway looks for the letter in the active
  layout, so these bindings would stop working in the Ukrainian one. The flag ties
  each of them to the physical key.
- **Verified** with key events sent through the keyboard's own input device:
  Alt+Shift switches both ways; "hello" and "привіт" were typed into one terminal;
  `Ctrl+C`, `$mod+d`, `$mod+q`, `$mod+f` and `$mod+Shift+f` work in the Ukrainian
  layout. Not run: `$mod+Shift+c` and `$mod+Shift+e`, changed in the same way.
- **Note:** to check a config over SSH, use
  `WLR_BACKENDS=headless sway -C -c ~/.config/sway/config`. Without the variable
  the check fails because Sway cannot open the display.
- **Reverse:** `cp ~/.config/sway/config.bak-ua ~/.config/sway/config &&
  swaymsg reload`.
- **Backup:** `~/.config/sway/config.bak-ua`.

### G5 — Waybar with a keyboard layout indicator (done)

- **Change:** new files in `~/.config/waybar/` and a `bar` block at the end of
  `~/.config/sway/config`:

  | File | Purpose |
  |---|---|
  | `config` | modules: workspaces on the left, clock in the centre, layout and Wi-Fi on the right |
  | `style.css` | DejaVu Sans 11 px, plain text, same colours as the terminal |
  | `start.sh` | passes the display address to the user services, then starts `waybar` |

- **Size:** 16 logical px, 20 physical. Terminal windows went from 359 to 343
  logical px in height.
- **Layout indicator:** `sway/language` shows `us` or `ua` and follows Alt+Shift.
  It was not in the brief; the device owner asked for it.
- **Reverse:** `cp ~/.config/sway/config.bak-g5 ~/.config/sway/config &&
  rm -r ~/.config/waybar && swaymsg reload`.
- **Backup:** `~/.config/sway/config.bak-g5`.

**Defect found: the bar did not appear.** Waybar asks `xdg-desktop-portal` for
settings at startup. The portal's GTK part failed with `cannot open display`,
because this Sway config never passed `WAYLAND_DISPLAY` to the user services. The
request ran into a 25 s timeout and Waybar then exited. `start.sh` sets the
variables with `dbus-update-activation-environment` before starting the bar.
With the services stopped and the variables cleared, as after power-on, the bar
now appears in 0.9 s. Do not replace `start.sh` with a plain `waybar` in the
`bar` block.

After a failed portal start, D-Bus holds the failed request for two minutes and
every new Waybar start hangs too. Wait it out before testing again.

**Gate:**

| Check | Result |
|---|---|
| fits 512 logical px, nothing cut off | passed, from `grim` captures |
| clock is live | 05:36, then 05:37 in a later capture |
| network matches the system | same SSID as `nmcli`; signal 55% against 57% |
| workspaces match Sway | buttons 1 and 2 while two workspaces existed, then 1 |
| layout indicator | `ua` after switching, `us` after switching back |
| no emoji, icon fonts or blank boxes | passed; the config is ASCII only |
| exactly one process | passed, also after `swaymsg reload`; `waybar.service` stays inactive |

Memory: 49 MB. After a real reboot, done at G7, the bar was ready about 8 s after
Sway started. Not tested: the "no net" text, because disconnecting Wi-Fi would cut
SSH.

### G6 — Launcher grid and bar button (done)

- **Change:** `~/.config/wofi/config` and `~/.config/wofi/style.css` (new); a
  `custom/launcher` module, shown as `apps`, in `~/.config/waybar/`. The button runs
  the same toggle command as `$mod+d`.
- **Different from the plan in the brief:**
  1. **Two columns, not three.** `wofi` does not wrap long names, so every column is
     as wide as the longest one, about 245 logical px. With three columns the third
     was outside the screen and its applications could not be reached.
  2. **`single_click=true`.** By default an entry needs a double tap.
  3. **`height=368`, not 100%.** This is 384 minus the 16 px bar. The bar stays
     visible, so the launcher can be closed without the keyboard.
- **Reverse:** `rm -r ~/.config/wofi`, then remove `"custom/launcher"` from
  `~/.config/waybar/config` and run `swaymsg reload`.
- **Backup:** none needed for the new files.

**Gate:** tested with key and touch events sent through the device's own input
devices.

| Check | Result |
|---|---|
| opens by `$mod+d` and by a tap on the button | passed |
| second press or tap closes it | passed |
| never more than one `wofi` process | passed, five quick presses |
| applications listed with icons | passed, 38 entries, none without an icon |
| a swipe scrolls and starts nothing | passed |
| terminal and Chromium fill the screen | passed, 512x343 each |
| focus returns to the previous window | passed |

### Chromium keyring prompt, a side effect of G5

- **Problem:** Chromium opened with a "Choose password for new keyring" window.
  Until G5 the keyring prompt had no display address and could not appear, so
  Chromium went on without it. `start.sh` now passes that address.
- **Change:** `~/.local/share/applications/chromium.desktop`, a copy of the system
  file with `--password-store=basic`. Saved passwords are then not protected by a
  keyring password.
- **Verified:** Chromium starts from the launcher without the prompt.
- **Reverse:** `rm ~/.local/share/applications/chromium.desktop`.

### G7 — Revert to the stock desktop and back (done)

The cycle was run on the device on 2026-12-29:

| Step | Result |
|---|---|
| `set-default graphical.target`, reboot | SSH back after 32 s |
| lightdm | active, stopped at the login screen |
| stock desktop | works, seen in a screenshot: panel, wallpaper, icons |
| `set-default multi-user.target`, reboot | SSH back after 41 s |
| Sway and the bar | both running, lightdm inactive |

To take the screenshot, `autologin-user=ich` was set in `/etc/lightdm/lightdm.conf`
for a moment and the file was then put back unchanged. Autologin was turned on for
good later the same day, see below.

**Defect found: Sway also tried to start next to the stock desktop.** tty1 logs in
automatically with either boot target, so the block in `~/.profile` ran there too.
Sway failed after 10 s because lightdm held the screen.

- **Change:** the block in `~/.profile` now also requires
  `systemctl get-default` to be `multi-user.target`.
- **Verified:** with `graphical.target` selected, a new login on tty1 did not start
  Sway; after the return to `multi-user.target` Sway started as before.
- **Reverse:** `cp ~/.profile.bak-g7 ~/.profile`.
- **Backup:** `~/.profile.bak-g7`.

### Autologin of the stock desktop turned on again

- **Change:** `/etc/lightdm/lightdm.conf` line 120, from `#autologin-user=` to
  `autologin-user=ich`. The file is now identical to the G0 backup.
- **Why:** decision of the device owner, so that the stock desktop opens without a
  password after a revert.
- **Effect in Sway mode:** none, lightdm does not run there.
- **Verified:** the same line opened the desktop during the G7 test. Not repeated
  with another reboot.
- **Reverse:** `sudo cp ~/sway-migration-backup/etc/lightdm.conf.autologin-off
  /etc/lightdm/lightdm.conf`.
- **Backup:** `~/sway-migration-backup/etc/lightdm.conf.autologin-off`.

### G9 — Battery (closed, no battery level available)

Checked again on 2026-12-29: `/sys/class/power_supply/` is empty, UPower lists no
battery, and `i2c-1` holds only the touchscreen at `0x5d`. Together with the
firmware findings in `G1_FINDINGS.md` this means the system has no source for a
battery level, so the bar does not show one. No change was made to the device.

Not taken, by decision of the device owner:

1. **Under-voltage flag** (`vcgencmd get_throttled`) as a warning: it reports a
   voltage drop, not the charge, and could be mistaken for a battery level.
2. **Custom RP2040 firmware:** it is not known whether the battery is wired to an
   analog input of the controller, and a failed flash leaves the device without a
   keyboard.

### On-screen keyboard with a button in the bar

- **Why:** the physical keys carry only English letters, so typing Ukrainian on them
  is hard. Asked for by the device owner. The brief had the on-screen keyboard as an
  optional step.
- **Program:** `squeekboard`, already part of the system image. Nothing installed.
- **Change:**

  | File or setting | Purpose |
  |---|---|
  | `~/.config/waybar/config`, `style.css` | `kbd` button that shows and hides the keyboard |
  | `~/.config/waybar/keyboard.sh` | the toggle; hiding ends the program |
  | `~/.local/share/squeekboard/keyboards/terminal/ua.yaml` | Ukrainian layout: 33 letters and the apostrophe on the first page, plus Tab, Ctrl, Alt and arrows |
  | `~/.local/share/squeekboard/keyboards/ua.yaml` | link to the same file, for other windows |
  | `org.gnome.desktop.input-sources sources` | `[('xkb', 'ua'), ('xkb', 'us')]`, was `[('xkb', 'us')]`; the first one opens |
  | `sm.puri.Squeekboard scale-in-horizontal-screen-orientation` | `2.0`, was `1.0` |

- **Own layout:** squeekboard has no Ukrainian layout for terminal windows and shows
  English there. It reads own layouts only from the directory named in
  `SQUEEKBOARD_KEYBOARDSDIR`, which `keyboard.sh` sets.
- **Size:** 200 of 480 physical px, about ten lines of terminal text remain. At the
  default scale the keys were only 22 px high.
- **Language:** the globe key switches between Ukrainian and English; the last choice
  is remembered.
- **Layout indicator replaced:** Waybar's `sway/language` went blank as soon as the
  on-screen keyboard connected, because that device has no layout name.
  `~/.config/waybar/layout.sh` now shows the layout of the physical keyboard only.
  `start.sh` ends the previous copy of it on every reload.
- **Verified** with taps sent through the touchscreen device: every letter, a capital
  letter, apostrophe, space and Enter in a terminal; switching to English; hiding;
  typing in both layouts on the physical keyboard afterwards.
- **Reverse:** remove `custom/keyboard` from `~/.config/waybar/config` and run
  `swaymsg reload`; delete `~/.config/waybar/keyboard.sh` and
  `~/.local/share/squeekboard`; then `gsettings reset org.gnome.desktop.input-sources
  sources` and `gsettings reset sm.puri.Squeekboard
  scale-in-horizontal-screen-orientation`.

### Packages for Pocket Shell

- **Change:** `sudo apt-get install -y gir1.2-adw-1 gir1.2-gtk-4.0` (also installs
  `gir1.2-graphene-1.0`), and a first copy of the application in `~/pocket-shell/`.
- **Why:** Python access to GTK 4 and libadwaita for the prototype.
- **Reverse:** `sudo apt-get remove gir1.2-adw-1 gir1.2-gtk-4.0
  gir1.2-graphene-1.0` and `rm -r ~/pocket-shell`.

### Launcher shown when the session starts

- **Why:** after power-on the screen was empty until the launcher was opened by hand.
- **Change:** `exec $menu` in `~/.config/sway/config`. `exec` runs only when Sway
  starts, so a reload does not open the launcher again.
- **Verified** in an invisible second Sway with the same configuration: the launcher
  opens once above the bar, and a reload does not open a second one. Not yet seen on
  a real start of the device.
- **Reverse:** `cp ~/.config/sway/config.bak-menu ~/.config/sway/config`.

### Bluetooth page in the menu

- **Why:** headphones (AirPods) will be the microphone; the system had no page for
  Bluetooth outside the stock desktop.
- **Change:** own GTK 4 window, `bluetooth_page/` in this repository, copied to
  `~/pocket-shell/`, with `~/.local/share/applications/bluetooth.desktop`. It searches
  for 60 seconds, pairs, connects, disconnects and forgets devices through BlueZ.
- **Not used:** `blueman`. It would install 13 packages and upgrade NetworkManager,
  which carries the Wi-Fi connection.
- **Measured:** window after 0.2 s, 37 MB. With the graphics driver it was 0.4 s and
  100 MB, so the page sets `GSK_RENDERER=cairo`.
- **Verified:** pairing, connecting, refusal, forgetting and the code for a keyboard
  against a stand-in for BlueZ (`tests/test_bluetooth.py`); search with the real
  adapter; AirPods Pro 3 paired by the owner, sound and microphone work.
- **Reverse:** `rm -r ~/pocket-shell/bluetooth_page
  ~/.local/share/applications/bluetooth.desktop`.

### Speech: RHVoice installed, recognition with Gemma checked

- **Change:** `sudo apt-get install -y --no-install-recommends rhvoice
  rhvoice-ukrainian` (also `libao4`, `libao-common`, `libportaudio2`, `libsonic0`,
  `librhvoice-core10`, `librhvoice-audio2`). No existing package was upgraded.
- **Speech from text:** four Ukrainian voices (`natalia`, `marianna`, `anatol`,
  `volodymyr`); 10-13 s of speech are made in 0.6-0.7 s.
- **Text from speech:** Gemma 4 E2B in LiteRT-LM accepts audio, up to 30 s at a time.
  Two recordings made with RHVoice, one of them with noise added, came back correct
  except for one missing word. 11.6 s of speech took 8.9 s, the first recording after
  the start 17.2 s. This was synthetic speech; a human voice has not been tried.
- **Reverse:** `sudo apt-get remove rhvoice rhvoice-ukrainian && sudo apt-get
  autoremove`.

### Voice Demo in the menu

- **What it does:** press Talk, speak, press Done. Gemma turns the recording into
  text, answers it, and RHVoice reads the answer aloud sentence by sentence while the
  rest is still being written. Everything runs on the device.
- **Change:** `voice_demo/` in this repository, copied to `~/pocket-shell/`, with
  `~/.local/share/applications/voice-demo.desktop`. The Headphones button opens the
  Bluetooth list; headphones paired before are connected at the start.
- **Measured** with a phrase made by RHVoice and played into a virtual microphone:
  8 s of speech became text in 6.0 s, the voice started 3.4 s after that. The window
  takes 39 MB, the model process up to 1.5 GB of resident memory.
- **Long dictation, up to 5 minutes:** the model accepts 30 s at a time, so the
  recording is cut in pauses into pieces of 10-20 s, and each is recognised while the
  dictation goes on. Tried with 56 s of synthetic speech: 118 of 119 words correct, the
  text was complete 14 s after Done. Five minutes have not been tried.
- **Voices:** the Voice button (`V`) goes through `natalia`, `marianna`, `anatol` and
  `volodymyr`; each one introduces itself. The choice is kept in
  `~/.config/voice-demo/voice`.
- **Tried by the owner with AirPods Pro 3 and a human voice: works.** The first letters
  of the answer were missing. The system starts to send sound within 0.15 s, so the
  rest is lost in the radio link or the headphones. The demo now plays silence from the
  moment the answer is requested, at least 1.5 s before the first word.
- **Three problems found and fixed on the way:**
  1. Without a microphone the system records what the loudspeaker plays. The demo now
     checks that the default source is a microphone.
  2. In LiteRT-LM 0.21 a conversation that was stopped once gives only empty answers.
     `gemma_worker.py` now continues in a new conversation with the same history. This
     concerned Pocket Shell as well.
  3. The model left out a dictated sentence that began with "tell me". The instruction
     now says to write down requests as well and not to answer them.
- **Not tried yet:** sound from the loudspeaker.
- **Reverse:** `rm -r ~/pocket-shell/voice_demo ~/.config/voice-demo
  ~/.local/share/applications/voice-demo.desktop`.

### Pocket Shell in the menu, prototype phase 1

- **Change:** `~/.local/share/applications/pocket-shell.desktop`; `pocket_shell/`
  updated in `~/pocket-shell/`.
- **Verified** in an invisible second Sway with the real model: sending, the answer
  while it is produced, Stop and the next question after it, a new conversation. The
  window appears after 0.4 s and takes 37 MB; the model is ready 3 s after the start
  when its files are already in memory.
- **Fixed:** shortcuts such as Ctrl+C did not work with a keyboard that has its own key
  codes, such as the on-screen one, while Ukrainian was active. They now go by the
  letter: Cyrillic `с` counts as `c`.
- **Answers:** temperature 0.3 instead of the library's 1.0. Before that, Ukrainian
  answers had invented words and once Korean letters. Voice Demo uses it as well.
- **Reverse:** `rm ~/.local/share/applications/pocket-shell.desktop`.

### Pocket Shell, prototype phases 2 to 5

- **Change:** `pocket_shell/`, `voice_demo/` and `bluetooth_page/` updated in
  `~/pocket-shell/`; `sudo apt-get install -y --no-install-recommends rhvoice-english`
  (63 MB). `audio.py` moved from `voice_demo/` to `pocket_shell/`, both programs use it.
- **Formatted answers:** headings, lists, code, tables, links. A line is formatted when
  it is complete; the last one is plain text until then.
- **Conversations** are saved in `~/.local/share/pocket-shell/conversations/`, one file
  each, message by message. An earlier one can be opened and continued: the model gets
  its messages again.
- **Text from a file:** up to 6000 characters, UTF-8 only. The model reads about 95
  tokens/s; with a file of 5900 characters the answer began after 19 s.
- **Voice:** dictation up to five minutes into the message field, answers read aloud
  sentence by sentence, the four voices, the list of headphones. Headphones paired
  before are connected at the start, as in Voice Demo. From the end of a 3.6 s dictation
  to the first spoken word: 10 s. English words are now read by an English voice.
- **When a conversation is too long** for the 4096 tokens of the model, its oldest
  messages are left out and a note says so. A message that does not fit by itself is
  refused and stays in the message field.
- **Measured:** the window takes 42 MB, the model process up to 1.6 GB of resident
  memory (1.1 GB if shared pages are divided), ready 3 s after the start.
- **Found and fixed on the way:**
  1. When a recording ended within a word, the model added the text of its own
     instruction. Recordings now end with a second of silence. Voice Demo had this too.
  2. Without a given language the model sometimes wrote Ukrainian speech down in
     Russian. The language is therefore a setting, Ukrainian at first.
- **Known limit:** Stop during "reading the message" takes effect only when the model
  has read all of it, up to 30 s for the longest messages.
- **Verified** in an invisible second Sway: with the real model, RHVoice and a recorded
  phrase in place of the microphone; the pages and error cases with a stand-in for the
  model and for BlueZ. **Not tried yet:** the touchscreen, real headphones and a human
  voice in this program.
- **Reverse:** `git checkout 24da4fb` and copy the three folders again; `rm -r
  ~/.local/share/pocket-shell ~/.config/pocket-shell`; `sudo apt-get remove
  rhvoice-english`.

### Pocket Shell, list of keys

- **Why:** the keys were shown only until the first message. Asked for by the device
  owner.
- **Change:** `Ctrl+K` or the `Keys` button opens a page with all keys of the program
  and the most useful ones of the device. It can be opened at any time, also during an
  answer or a dictation. A shortcut pressed on this page closes it and works at once.
  The start text names `Ctrl+K`.
- **Installed** on 2026-12-30 in `~/pocket-shell/`; the checksums of all 20 files are the
  same as in the repository.
- **Verified** on the device in an invisible second Sway: the page and its buttons, the
  shortcuts pressed on it, stopping an answer and a dictation from it, an answer of the
  real model. All 67 unit tests pass on the device. **Not tried yet:** the touchscreen.
- **Known:** GTK sometimes writes "Trying to snapshot GtkGizmo without a current
  allocation" when an answer grows while another page covers the chat. The version before
  this one does it too; nothing wrong is seen in the window.
- **Reverse:** `git checkout ba776b8 -- pocket_shell` and copy the folder again.

## Current device state

Checked on 2026-12-26; the bar, keyboard and local model rows on 2026-12-29.

| | |
|---|---|
| Boots to | console (`multi-user.target`), autologin `ich` on tty1 |
| Session | Sway, started from `~/.profile` on tty1 only |
| Rendering | GPU (`V3D 7.1.7.0`) through `WLR_RENDER_DRM_DEVICE` |
| Stock desktop | intact — lightdm installed and enabled, not started; autologin `ich` |
| Waybar | bottom bar, started by Sway through `~/.config/waybar/start.sh`. `graphical-session.target` is inactive under Sway, so `waybar.service` does not start a second bar |
| Launcher | `wofi`, two-column grid; opens when the session starts; `$mod+d` or the `apps` button in the bar opens and closes it |
| Bluetooth | own page in the menu; AirPods Pro 3 paired |
| Pocket Shell | in the menu: chat with the local model, by keyboard or voice |
| Voice | "Voice Demo" in the menu: Gemma recognises speech and answers, RHVoice reads aloud; needs a microphone |
| Battery | no level available to the system; closed at G9 |
| Keyboard | English (US) and Ukrainian, switched with Alt+Shift; on-screen keyboard behind the `kbd` button |
| Local model | Gemma 4 E2B in `~/llm`, started from the menu as "LLM Chat"; 1.8 GB of disk space left |

### Full rollback to the stock desktop

Single step, from the console or over SSH:

```bash
sudo systemctl set-default graphical.target && sudo reboot
```

This alone restores the stock desktop; the Sway files below become inert but can
also be removed:

```bash
rm -rf ~/.config/sway ~/.config/waybar ~/.config/wofi
rm ~/.local/share/applications/chromium.desktop
cp ~/sway-migration-backup/.profile ~/.profile
sudo rm /etc/sudoers.d/020-apt-nopasswd
sudo apt-get remove sway waybar foot wl-clipboard wofi wev
sudo apt-get autoremove
```

The single-step command was run and verified at G7. The removal commands above have
not been run.
