# Claude Code Brief: Sway-based UI for PocketTerm35

## Goal

Replace the default Raspberry Pi OS desktop on a Waveshare PocketTerm35 with a
lightweight, touch- and keyboard-friendly Sway environment that fits a
640x480 landscape screen: windows are always full-screen or simply tiled, a thin
status bar shows Wi-Fi and battery, and a full-screen icon grid launcher
(nwg-drawer) opens on a key press or a tap. The result must feel like a
purpose-built handheld UI rather than a shrunken desktop.

## Device and starting point

- Waveshare PocketTerm35: 3.5-inch 640x480 IPS touchscreen, 67-key QWERTY
  keyboard, RP2040 handling keyboard/brightness/volume, UPS with battery.
- Compute: Raspberry Pi 5 (fallback: Pi 4).
- OS: stock Raspberry Pi OS (Bookworm or newer, 64-bit) already installed and
  booting into the default desktop. Display, touch and keyboard are confirmed
  working there before you start. Do not reinstall the OS.
- You have SSH access to the device and sudo rights.

### Access notes

- User `ich`. The address and other connection details live in
  `term35-connect.txt` (untracked; keep it out of version control).
- The SD card was reflashed on 2026-09-09 after the original password was lost.
  Imaged with SSH public-key authentication; the workstation's `id_ed25519` key
  should authenticate without a password.
- The host key changes on every reflash. Clear stale entries with
  `ssh-keygen -R <device-ip>` before the first connection, or SSH will refuse
  to authenticate at all (it disables password *and* keyboard-interactive auth
  when a known_hosts entry conflicts, which looks like a wrong password).
- The pre-reflash image reported Debian 13 (Trixie), not Bookworm. Confirm the
  actual release at G1 and check package availability before assuming the task
  list below is installable as written.

## Constraints

- Keep Raspberry Pi OS as the base. Add packages via apt only; do not build
  from source unless a required package is missing.
- Do not remove the stock desktop. It must remain available as a fallback.
- Every change must be reversible: keep backups of any system file you edit
  and record all changes in docs/CHANGELOG.md in the project folder.
- All configuration lives in the user's home directory under
  ~/.config/sway, ~/.config/waybar, ~/.config/nwg-drawer, ~/.config/foot.
- No emoji or icon fonts in bar or launcher text; use plain text and
  system icon themes only.
- Work step by step and verify each step on the device before moving on.

## Plan and validation gates

Each gate is a stop-step: the work does not move past it until the checks pass
**on the device**. A failed gate means fix or roll back, not proceed and revisit.

### G0 — Baseline (before any change)

**Status:** done (2026-09-09).

The stock desktop boots and is known-good. OS release, session type, display
outputs and input devices are recorded. Backups exist for every system file the
plan will touch.

*Gate:* a written baseline and a restore path. Without this there is nowhere to
roll back to.

### G1 — Reconnaissance (Task 1)

**Status:** done (2026-09-09). Results in `docs/G1_FINDINGS.md`.

Inspect and report before changing anything: OS version, session type
(X11/Wayland), display outputs (`wlr-randr` or `/sys/class/drm`), touch device
names (`libinput list-devices`). Determine whether the RP2040 exposes brightness
and volume as key codes (`wev`, or `libinput debug-events`).

*Gate:* exact output name, exact touch device name, and a yes/no on the media
keys. Writing config without these is guesswork.

### G2 — Packages (Task 2)

**Status:** done (2026-09-09), with `wofi` in place of `nwg-drawer`.

Install `sway waybar nwg-drawer foot wl-clipboard grim slurp network-manager`,
confirming NetworkManager if already present.

*Gate:* every package present, all from apt, none built from source:

```bash
for p in sway waybar nwg-drawer foot wl-clipboard grim slurp network-manager; do
  dpkg -s "$p" >/dev/null 2>&1 && echo "OK   $p" || echo "MISS $p"
done
```

**Resolved at G1:** `nwg-drawer` is **not in the Trixie repository**. The agreed
replacement is **`wofi`** (1.4.1, native Wayland, full-screen icon grid via
`--show drun` with `columns` plus CSS). Substitute `wofi` for `nwg-drawer`
throughout; do not build nwg-drawer from source.

### G3 — Boot path (Task 3) — highest risk

**Status:** done (2026-09-09). All three gate checks passed.

Set the Pi to boot to console with autologin via `raspi-config`, and start Sway
from the login shell on tty1 only.

*Gate, in order of importance:*

1. **SSH still works after reboot.** This is the only remote lifeline; if it
   breaks, roll back immediately.
2. Console autologin succeeds; Sway starts on tty1 and only on tty1.
3. The stock desktop is still installed and selectable.

### G4 — Sway configuration (Task 4)

**Status:** done (2026-09-09). All gate checks passed.

Output at 640x480 with correct rotation and scale, readable font and border
widths, new windows full-screen (`default_border none`, workspaces for switching
rather than side-by-side tiling), keybindings for launcher / terminal / close /
workspace navigation, touch input mapped to the display output.

**Resolved at G1 — no brightness or volume bindings.** The RP2040 handles both
entirely on-device and emits no HID codes: brightness `Fn+"+"` / `Fn+"-"` drives
PWM on GP20, volume `Fn+"E"` / `Fn+"R"` drives PWM on GP18, mute `Fn+"W"`
toggles GP19. Fourteen test presses produced zero input events, and the factory
CircuitPython source confirms the dispatch. These keys keep working regardless
of the compositor; Sway simply never sees them. The panel also reports 640x480
upright with `Transform: normal`, so the rotation contingency does not apply.

*Gate:*

- `wlr-randr` reports 640x480 and the correct orientation.
- A new window opens full-screen with no borders.
- Every bound key actually fires.
- **Touch mapping:** taps land where aimed — test the screen *corners*, not the
  centre. An unmapped touch device is nearly correct in the middle and visibly
  off at the edges, so a centre-only test passes a broken configuration.
- `grim screen.png` produces a full-size capture with nothing clipped.

### G5 — Waybar (Task 5)

**Status:** done (2026-12-29). All gate checks passed. Two additions to the plan
below: a keyboard layout indicator (`sway/language`), and a start script,
`~/.config/waybar/start.sh`, without which the bar does not appear. See
`docs/CHANGELOG.md`.

A single thin bar at the bottom with workspaces, Wi-Fi and clock, laid out to
fit the screen.

**Battery is deferred to G9.** G1 established that no battery telemetry reaches
the OS, so the battery module cannot be built here. Leave room for it in the bar
layout and carry on; do not block G5 on it.

#### Implementation

**Screen arithmetic first — it constrains everything else.** The output is
640x480 at `scale 1.25`, so Waybar sizes are in **logical** pixels on a
512x384 surface. A `"height": 20` bar therefore costs **25 physical pixels**,
not 20.

That matters because the tabbed workspace layout already spends 25 physical
pixels on its tab bar. Bar plus tab bar is 50 px of 480 — **over 10% of the
screen** on a device whose whole premise is one readable thing at a time.
Decide deliberately:

| Option | Cost | Note |
|---|---|---|
| `height: 20` logical | 25 px | matches the brief's "about 20 px" in logical terms |
| `height: 16` logical | 20 px | matches it in *physical* terms; tighter but legible at font 10 |
| bar + `$mod+f` to hide tabs | 25 px | user hides the tab bar when a window needs the height |

Start at 16 and raise it only if text clips. Measure with `grim`, do not judge
by eye over SSH.

**Kill the systemd collision before writing any config.** Installing Waybar at
G2 enabled a user unit:

```
/etc/systemd/user/graphical-session.target.wants/waybar.service
```

It is dormant today only because labwc never activates
`graphical-session.target`. A Sway session may well activate it, and then
`waybar.service` starts a second bar alongside the one Sway launches. Check
first, and if the target becomes active, mask the unit at user level (reversible,
and it does not stop the binary being launched directly):

```bash
systemctl --user is-active graphical-session.target
systemctl --user mask waybar.service     # only if the target is active
```

**Launch from the Sway config**, not from systemd, so the bar's lifetime is tied
to the session:

```
bar {
    swaybar_command waybar
}
```

**Files:** `~/.config/waybar/config` (JSON) and `~/.config/waybar/style.css`.

**Modules — three, no battery:**

```json
{
  "layer": "top",
  "position": "bottom",
  "height": 16,
  "modules-left":   ["sway/workspaces"],
  "modules-center": ["clock"],
  "modules-right":  ["network"],
  "sway/workspaces": { "disable-scroll": true, "format": "{name}" },
  "clock":   { "format": "{:%H:%M}", "tooltip": false },
  "network": {
    "format-wifi":         "{essid} {signalStrength}%",
    "format-ethernet":     "eth",
    "format-disconnected": "no net",
    "tooltip": false
  }
}
```

**Constraint reminder — no emoji, no icon fonts.** Waybar's stock examples are
full of Nerd Font glyphs; every one of them must be replaced with plain words as
above. A missing glyph renders as a blank box and is easy to miss over SSH.

**`"tooltip": false` everywhere.** Tooltips are a mouse affordance. On a
touchscreen a long press raises one with no way to dismiss it — the same trap
class as the launcher that could not be closed.

**style.css** must set an explicit font size (the default is sized for a
desktop) and remove padding that would push the bar wider than the screen:

```css
* { font-family: "DejaVu Sans"; font-size: 11px; min-height: 0; }
window#waybar { background: #1c1c1c; color: #d0d0d0; }
#workspaces button { padding: 0 4px; }
#clock, #network { padding: 0 6px; }
```

#### Gate

- The bar is visible and **fits 512 logical px with no module truncated** —
  confirm from a `grim` capture, not from the config.
- Every module shows a **live** value, cross-checked against the system:

  | Module | Cross-check |
  |---|---|
  | clock | minute advances between two captures |
  | network | `nmcli -t -f ACTIVE,SSID dev wifi` matches the SSID shown |
  | workspaces | `swaymsg -t get_workspaces` matches the buttons shown |

- No emoji, no icon fonts, no blank glyph boxes.
- Exactly **one** Waybar process: `pgrep -c waybar` returns 1.

### G6 — Launcher (Task 6)

**Status:** done (2026-12-29). All gate checks passed. Different from the plan
below: two columns instead of three, `single_click=true` for touch, and a height
that leaves the bar visible. See `docs/CHANGELOG.md`.

A full-screen application grid, opened by key **and** by touch.

**`nwg-drawer` is not in the Trixie repository** (established at G1). The agreed
replacement is **`wofi`**; do not build nwg-drawer from source.

#### Implementation

**It must be a toggle, not a launch.** This is not a preference — it is the
single most expensive defect found so far. `wofi` is a layer-shell surface
holding an **exclusive keyboard grab**. Every press of a plain launch binding
starts another instance, each adding another grab; with three alive, Sway
reported `seat0 focus = 0` and *every* key in the session stopped working. This
keyboard has no dedicated Escape key (Escape is `Fn+Q`), so the normal dismissal
is not discoverable and instances accumulate silently.

```
bindsym $mod+d exec pkill -x wofi || wofi --show drun
```

`pkill -x` fails when nothing is running, so `||` starts it; a second press
closes it.

**Files:** `~/.config/wofi/config` and `~/.config/wofi/style.css`.

**Full-screen grid, large targets:**

```
show=drun
width=100%
height=100%
columns=3
image_size=48
allow_images=true
allow_markup=false
insensitive=true
no_actions=true
prompt=
```

`columns=3` on a 512 px logical width gives roughly 170 px per cell — a
comfortable touch target. Four columns drops to 128 px, which is close to the
lower limit for a fingertip; do not go beyond four.

**style.css** must size rows for fingers rather than a mouse pointer:

```css
window { background-color: #1c1c1c; }
#entry { padding: 10px; }
#entry:selected { background-color: #2d5b8a; }
#text { color: #d0d0d0; font-family: "DejaVu Sans"; font-size: 12px; }
```

**Bind it to a Waybar button too**, so it is reachable by touch alone — the
brief requires the launcher to work without the keyboard:

```json
"custom/launcher": {
  "format": "apps",
  "on-click": "pkill -x wofi || wofi --show drun",
  "tooltip": false
}
```

Add `"custom/launcher"` to `modules-left`. Note the identical toggle command —
the button must not be a second way to spawn duplicates.

**Icons come from the system icon theme**, not from an icon font. If entries
appear without images, the missing piece is an icon theme
(`papirus-icon-theme` or the Adwaita icons already present), not a font.

#### Gate

- Opens by `$mod+d` **and** by tapping the Waybar button.
- **Pressing the key a second time closes it** — verify explicitly, and verify
  `pgrep -c wofi` never exceeds 1.
- Lists installed GUI applications with icons.
- Launches Chromium and a terminal, each filling the screen.
- After closing, keyboard focus returns to a window: `swaymsg -t get_tree`
  shows a focused container, not `seat0 focus = 0`.

### G7 — Revert (tested, not merely documented)

**Status:** done (2026-12-29). Both directions were run on the device and SSH
survived both reboots. Autologin of the stock desktop was off and is on again
since then. The claim below that the `~/.profile` block becomes inert was
wrong and is now fixed by an extra condition. See `docs/CHANGELOG.md`.

#### Implementation

The revert is one command, because G3 changed one thing that matters:

```bash
sudo systemctl set-default graphical.target && sudo reboot
```

Everything else — `~/.config/sway`, `~/.config/waybar`, `~/.config/wofi`, the
`~/.profile` block — becomes inert the moment Sway is no longer started, since
the profile block is guarded to `tty1` and lightdm takes over the session. The
guard is what makes the single-step revert honest rather than a simplification.

Run the full cycle on the device:

1. `sudo systemctl set-default graphical.target && sudo reboot`
2. **Verify SSH returns** — same lifeline check as G3.
3. Verify the stock desktop is actually running: `systemctl is-active lightdm`
   reports `active`, and a screenshot shows the desktop.
4. Restore Sway: `sudo systemctl set-default multi-user.target && sudo reboot`
5. Verify Sway is back and the bar is up.

A full teardown (removing configs and packages) is documented in `docs/CHANGELOG.md`
but is **not** part of this gate — the gate tests the fallback a user would
actually reach for, not a factory reset.

#### Gate

The cycle above is **executed on the device**, both directions, and SSH survives
both reboots. A revert path that has never been run is an assumption, not a
fallback.

### G8 — Documentation (Task 8)

**Status:** partial. Done: `docs/CHANGELOG.md`, `docs/KEYBINDINGS.md`, first version of
`README.md`. Left: run the install steps on a fresh card, final review.

#### Implementation

`README.md` must carry four things, aimed at someone who was not here:

1. **What this is** — one paragraph, and the fact that the stock desktop is
   still installed and one command away.
2. **Reproduce on a fresh SD card** — rpi-imager settings that matter (64-bit
   Pi OS *with desktop*, hostname, user, **SSH public-key auth**, Wi-Fi country),
   then the ordered steps: packages, boot target, the `~/.profile` guard, the
   config files. Note that the host key changes on every reflash and
   `ssh-keygen -R <ip>` is needed, because that failure looks exactly like a
   wrong password.
3. **Revert** — the single command, plus how to come back.
4. **Hardware facts that are not guessable** — link to `docs/G1_FINDINGS.md` and
   `docs/KEYBINDINGS.md` rather than repeating them.

`docs/CHANGELOG.md` must already list every change with its reversal; at this gate it
is reviewed for completeness against the device rather than extended.

#### Gate

- A reader could reproduce the setup from scratch and revert it using the
  documentation alone.
- Every entry in `docs/CHANGELOG.md` has a reversal command, and every backup
  referenced actually exists on the device (`ls ~/sway-migration-backup/`).
- `docs/KEYBINDINGS.md` matches the deployed Sway config — diff the binding list
  against `grep bindsym ~/.config/sway/config`.

### Optional — On-screen keyboard (Task 7)

**Status:** done (2026-12-29) with `squeekboard`, on request: the physical keys have
no Ukrainian letters. Opened and closed by the `kbd` button in the bar.

Enable `wvkbd` (in the Trixie repo, 0.15-1) or `squeekboard` (already installed)
**only if the physical keyboard is unavailable**. Skipped by default: the
hardware keyboard works, and an on-screen keyboard on a 384 px logical height
would consume roughly half the usable screen.

If it is ever needed, bind it as a toggle for the same reason as the launcher —
anything that can appear must have a visible way to disappear.

### G9 — Battery (deferred to last)

**Status:** closed with the negative result (2026-12-29), option 1 below, by
decision of the device owner. The statement is in `README.md` and `docs/CHANGELOG.md`.

Deliberately last, because nothing else depends on it and it may prove
impossible. G1 established there is **no host-visible battery telemetry**:

- `/sys/class/power_supply/` is empty.
- `i2cdetect` finds no fuel gauge — `i2c-1` holds only the Goodix touchscreen
  at `0x5d`; buses 13/14 are HDMI DDC and answer on every address.
- The factory CircuitPython firmware imports no `analogio` and reads no ADC.
- It imports no `usb_cdc` either, so `/dev/ttyACM0` exposes no query protocol.
- Vendor material mentions only "battery level LEDs".

#### Implementation options, in order of increasing risk

**1. Accept the negative result (recommended).** Document the absence in
`README.md` and `docs/CHANGELOG.md`, leave the module out of the bar, and close the
gate. This is an acceptable outcome, not a failure.

**2. Under-voltage as a crude proxy.** The Pi reports power problems even
without a fuel gauge:

```bash
vcgencmd get_throttled     # bit 0 = under-voltage now, bit 16 = since boot
```

A failing battery usually shows up here before the device dies. This is a
**warning, not a percentage** — a Waybar `custom` module polling it every 30 s
could show "low power" and nothing when healthy. Honest and cheap; it must not
be dressed up as a charge level.

**3. Custom RP2040 firmware (last resort, explicit decision required).** If the
battery is wired to an ADC pin, reflashed firmware could report charge over the
CDC link. The controller runs CircuitPython and the community repositories
provide working sources. The risk is concrete: **a failed flash leaves the
device with no keyboard**, and recovery means holding BOOTSEL and re-flashing
over USB from another machine. Do not start this without agreeing it first, and
back up the running `code.py` before touching anything.

#### Gate

Either a live battery indicator in Waybar, **or** a written statement in
`README.md` and `docs/CHANGELOG.md` that battery reporting is unavailable in
hardware, naming the two paths above and why they were not taken.
**Closing this gate with the negative result is an acceptable outcome.**

## Acceptance criteria

- Device boots straight into Sway with the bar visible and nothing cut off.
- Launcher opens via key and via tap, shows installed GUI apps, and launches
  Chromium and a terminal full-screen.
- Touch, keyboard and Wi-Fi status all work.
- Battery percentage works **or** its hardware unavailability is documented
  (G9) — this criterion is satisfied by either outcome.
- Brightness and volume keys still function on-device; they are outside the
  compositor by design, not a missing feature.
- Reverting to the stock desktop is a documented, single-step change.
- All edits are listed in docs/CHANGELOG.md.

## Known failure modes

Learned on this device, not theoretical:

- **G3 — losing SSH during the boot-path change** leaves the device
  unreachable. Verify SSH before trusting any other result from that step. The
  `~/.profile` launch block must be guarded to `tty1`, or every SSH login tries
  to start a compositor.
- **Anything without a visible exit becomes a trap.** Escape is `Fn+Q` and F11
  is `Fn+O` on this keyboard, so a launcher that only closes on Escape, a
  fullscreen window, or a tooltip that will not dismiss all read as "the device
  froze". Three separate defects in this project were this one cause. Every
  transient surface must toggle off with the key that opened it.
- **Raw input coordinates are not evidence.** `libinput debug-events` reports
  the panel's own orientation, not what applications receive. A calibration
  matrix derived from it broke working touch and had to be reverted. Verify
  input by tapping real UI elements.
- **Fullscreen swallows the first focus command.** `focus left/right` spends
  itself leaving fullscreen and moves focus nowhere, which looks like a dead
  key because the tab bar is hidden. Chain `fullscreen disable; focus ...`.
- **Published firmware maps do not match this unit.** The community Fn tables
  disagree with the hardware; trust `docs/KEYBINDINGS.md`, which was verified here.
