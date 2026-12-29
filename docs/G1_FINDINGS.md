# G1 — Reconnaissance findings

Device: `ich@PocketTerm35`. Recorded 2026-09-09.
Nothing on the device has been reconfigured at this point; the only change is
the `i2c-tools` package installed for bus scanning (see Changes below).

## Platform

| | |
|---|---|
| Board | Raspberry Pi 5 Model B Rev 1.0, 4 GB |
| OS | Debian GNU/Linux 13 (trixie), `VERSION_ID=13` |
| Kernel | 6.18.34+rpt-rpi-2712 aarch64 |
| Boot target | `graphical.target`, lightdm active |
| Compositor | **labwc** (Wayland) — Trixie's Pi OS default |

The brief assumed Bookworm; the installed release is Trixie. This is what makes
`nwg-drawer` unavailable (see Blockers).

## Display

| | |
|---|---|
| Output name | **`HDMI-A-1`** |
| Panel | YDK WS-35-640 |
| Current mode | 640x480 @ 75 Hz (preferred) |
| Other mode | 800x600 @ 75 Hz |
| Transform | `normal` — **no rotation needed** |
| Scale | 1.0 |

The panel reports 640x480 natively and upright, so the rotation contingency in
Task 4 does not apply.

## Input

| Device | Node | Notes |
|---|---|---|
| `Goodix Capacitive TouchScreen` | `event7`, i2c `0x5d` on `i2c-1` | 5-point multitouch, `calib` capable |
| `My Company My Custom Pico Keyboard` | `event5` | RP2040 |
| `My Company My Custom Pico Mouse` | `event6` | RP2040 |
| `pwr_button` | `event0` | |

User `ich` is in the `input` group, so event devices are readable without sudo.

## RP2040 keyboard controller

USB `1209:0001`, product `My Custom Pico`. It runs **CircuitPython** and exposes
five interfaces:

| Interface | Class | Driver | Name |
|---|---|---|---|
| `1-1:1.0` | 02 | cdc_acm | CircuitPython CDC control |
| `1-1:1.1` | 0a | cdc_acm | CircuitPython CDC data |
| `1-1:1.2` | 03 | usbhid | CircuitPython HID |
| `1-1:1.3` | 01 | snd-usb-audio | CircuitPython Audio |
| `1-1:1.4` | 01 | snd-usb-audio | CircuitPython MIDI |

Consequences:

- `/dev/ttyACM0` is the CircuitPython REPL. Do **not** send Ctrl-C to it while
  the device is in use — that interrupts the firmware and kills the keyboard.
- Device audio is USB audio from the RP2040, not the Pi's own output. The
  notification sound planned in the product vision goes through this path.
- No USB mass-storage interface is exposed, so `code.py` is not readable from
  the Pi.

## Brightness and volume — not visible to the OS

Captured with `libinput debug-events --show-keycodes` while the sequence
brightness up x3, down x3, volume up x3, down x3, mute x1, then the control
letters a/b/c was pressed on the device.

Result: **only the control letters produced events.**

```
event5   KEYBOARD_KEY   +0.000s   KEY_A (30) pressed
event5   KEYBOARD_KEY   +2.656s   KEY_B (48) pressed
event5   KEYBOARD_KEY   +5.336s   KEY_C (46) pressed
```

Fourteen brightness/volume/mute presses generated **zero** input events. The
RP2040 handles both functions entirely on-device:

- Brightness — PWM on GP20 (0-65535 duty, inverted: lower duty = brighter).
- Volume and mute — the audio endpoint *is* the RP2040 (USB audio class), and
  GP19 toggles mute locally, so the host never sees a key.

**Consequence for Task 4:** the brief's "brightness and volume if the RP2040
exposes them as keys" is answered — it does not. No brightness or volume
keybindings can be written into the Sway config; the hardware keys keep working
on their own, independently of the compositor. `/sys/class/backlight/` is empty,
confirming there is no sysfs path either.

### Confirmed against the firmware source

The factory firmware running on this device is CircuitPython. Its source is
archived as `waveshare_original_code.py` in the community TinyGo repo, and the
TinyGo reimplementation agrees with it line for line:

| Function | Key | Pin | Mechanism |
|---|---|---|---|
| Brightness up/down | **Fn+"+" / Fn+"-"** | **GP20** | `BL_PWM_RP = pwmio.PWMOut(board.GP20, frequency=5000, duty_cycle=5000)`, adjusted in 6553-unit steps |
| Volume up/down | **Fn+"E" / Fn+"R"** | **GP18** | `AD_PWM_RP = pwmio.PWMOut(board.GP18, frequency=5000, duty_cycle=32700)`, analog gain |
| Mute | **Fn+"W"** | GP19 | `pinGP19.Set(!pinGP19.Get())` — GPIO toggle |

### Fn layer — confirmed on this unit by the device owner

| Combination | Function |
|---|---|
| `Fn+"Q"` | **Escape** — there is no dedicated Esc key |
| `Fn+"X"` | Home |
| `Fn+"O"` | F11 |
| `Fn+"P"` | F12 |
| `Fn+"+"` / `Fn+"-"` | brightness up/down (local PWM, GP20) |
| `Fn+"E"` / `Fn+"R"` | volume up/down (local PWM, GP18) |
| `Fn+"W"` | mute (GPIO GP19) |
| `Fn+Backspace` | Delete |

**The published firmware map does not match this unit.** The FN_MAP archived in
the community TinyGo repo lists `Fn+E` as Escape, `Fn+R` as Home, `Fn+O` as
Delete and `Fn+P` as F11. On this device those are, respectively, volume up,
volume down, F11 and F12 — Escape is `Fn+Q` and Home is `Fn+X`. Nearly every
published position is shifted. Treat the online matrix
as indicative only — this unit's firmware differs. The mapping above is what was
verified on the hardware.

**Consequence for the UI:** Escape requires a two-key combination, so any
interface element that can only be dismissed with Escape is a usability trap.
The Sway launcher binding was made a toggle for exactly this reason — see the
`$mod+d` note in `~/.config/sway/config`.

In the TinyGo port the dispatch is explicit: keys with codes `>= 0x1000` are
routed to `executeSpecialKey()`, which drives PWM/GPIO **instead of** emitting a
USB HID report. This is why fourteen presses produced zero host events.

Two further negatives from the same source, both relevant later:

- **No `analogio` import and no ADC read anywhere** — the factory firmware does
  not measure battery voltage. This independently corroborates the battery
  finding below.
- **No `usb_cdc` import** — the firmware exposes the CDC interface but does not
  listen on it. There is no serial command protocol for the host to set
  brightness or query status, so `/dev/ttyACM0` offers no control path.

Volume is analog gain on the RP2040 side, while audio itself arrives from the Pi
over USB audio class. Software mixer control on the Pi (`wpctl`, `amixer`)
therefore still works and is independent of the Fn keys — the two adjust
different stages of the same chain.

Media keys (prev/play/next) are documented as real USB consumer-control codes
and were not part of this capture; they remain bindable if wanted.

## Battery — not readable by the OS

| Check | Result |
|---|---|
| `/sys/class/power_supply/` | empty |
| `i2cdetect -y 1` | only `UU` at `0x5d` (Goodix touchscreen, driver bound) |
| `i2cdetect -y 13`, `-y 14` | all addresses respond — these are HDMI DDC buses, phantom |
| Firmware README | no battery, ADC, or fuel-gauge mention |
| Factory firmware source | no `analogio`, no ADC read — battery is not measured |
| Vendor docs | "UPS power management" and "battery level LEDs" only |

There is **no fuel gauge on I2C and no host-visible battery telemetry**. The UPS
appears to report charge via hardware LEDs only. The Waybar battery module
required by G5 and by the brief's acceptance criteria cannot be built as
specified.

Unexplored path: the battery may be wired to an RP2040 ADC pin. Since the
controller runs CircuitPython, custom firmware could report charge over the CDC
serial link. That means reflashing the keyboard controller — out of scope for
this brief and risky, as a failed flash leaves the device without a keyboard.

## Package availability on Trixie

| Package | Status |
|---|---|
| sway | available 1.10.1-2+rpt1 |
| waybar | available 0.12.0-1 |
| foot | available 1.21.0-2 |
| wl-clipboard | available 2.2.1-2 |
| wvkbd | available 0.15-1 |
| wev | available 1.0.0-3+b1 |
| grim, slurp, network-manager, squeekboard | already installed |
| **nwg-drawer** | **NOT IN REPO** |

Launcher alternatives present in the repo: `wofi` 1.4.1, `fuzzel` 1.12.0,
`tofi` 0.9.1, `rofi` 1.7.5, `bemenu` 0.6.15, `j4-dmenu-desktop` 3.2.
**Agreed replacement: `wofi`** — native Wayland, supports a full-screen icon
grid via `--show drun` with `columns` plus CSS, closest to nwg-drawer's role.

## Blockers carried into G2

1. **`nwg-drawer` unavailable** — resolved: use `wofi`. Brief's Task 6 and G6
   need rewording accordingly.
2. **No battery telemetry** — unresolved. G5 and the acceptance criteria both
   require a working battery percentage. Needs a decision: drop the module,
   show charging state only if any proxy exists, or take on custom RP2040
   firmware as separate work.

## Changes made to the device so far

| Change | Reversal |
|---|---|
| Installed `i2c-tools` (apt) for bus scanning | `sudo apt-get remove i2c-tools` |
| Added workstation `id_ed25519` to `~/.ssh/authorized_keys` | remove that line |

Temporary capture logs (`/tmp/keys.log`, `/tmp/apt-i2c.log`) were removed. No
system configuration files have been edited. No backups were needed yet.
