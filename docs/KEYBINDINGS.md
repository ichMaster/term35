# PocketTerm35 — keys

`CMD` is the physical key labelled **CMD** (`Keycode.WINDOWS` in the RP2040
matrix, bottom row). It is Sway's `$mod`.

## Sway

| Keys | Action |
|---|---|
| `CMD+Enter` | terminal (foot) |
| `CMD+D`, or tap `apps` in the bar | launcher — **press or tap again to close it** |
| `CMD+←` / `CMD+→` | previous / next tab |
| `CMD+Tab` | next tab |
| `CMD+Shift+Tab` | previous tab |
| `CMD+Q` | close window |
| `CMD+F` | fullscreen on/off (hides the tab bar) |
| `CMD+Shift+F` | **force-exit fullscreen** — works even when the application asked for it |
| `CMD+1` … `CMD+4` | go to workspace 1-4 |
| `CMD+Shift+1` … `4` | move window to workspace 1-4 |
| `CMD+Shift+←` / `→` | previous / next workspace |
| `CMD+Space` | floating on/off |
| `Alt+Shift` | switch between English and Ukrainian |
| tap `kbd` in the bar | show or hide the on-screen keyboard (Ukrainian; the globe key switches to English) |
| `CMD+Shift+C` | reload the Sway config |
| `CMD+Shift+E` | exit Sway (asks first) |
| `CMD+Print` | screenshot to `~/screenshot-<date>.png` |

Windows never split the screen — every application is a full-width tab.

## Pocket Shell

The letters work in both layouts: Cyrillic `с` counts as `c`.

| Keys | Action |
|---|---|
| `Enter` / `Shift+Enter` | send / new line |
| `Ctrl+C` | stop the answer, the dictation, or the voice; otherwise copy |
| `Ctrl+N` | new conversation |
| `Ctrl+O` | list of saved conversations |
| `Ctrl+F` | insert text from a file |
| `Ctrl+T` | talk, press again when done; the text goes into the message |
| `Enter` during a dictation | done, and send at once |
| `Ctrl+L` | language of the dictation: Ukrainian or English |
| `Ctrl+R` | read answers aloud, on or off; turning it on reads the latest answer again |
| `Ctrl+G` | next voice |
| `Ctrl+B` | headphones, voice and language settings |
| `Ctrl+E` | show or hide the text of files in your messages |
| `PageUp` / `PageDown`, `Ctrl+↑` / `Ctrl+↓` | scroll |
| `Ctrl+K`, or tap `Keys` | list of all keys; a `Ctrl` shortcut pressed there closes the list and works at once |

In the lists: type to find, `↑` / `↓` and `Enter` choose, `Backspace` goes to the
folder above, `Delete` (`Fn+Backspace`) twice deletes a conversation, `Escape` or the
same `Ctrl` key closes the list.

## Bluetooth page

| Keys | Action |
|---|---|
| `↑` / `↓` | choose a device |
| `Enter`, or tap | pair, connect or disconnect |
| `Backspace` twice, or tap `Forget` twice | forget a paired device |
| `S` | start or stop the search |

## Voice Demo

| Keys | Action |
|---|---|
| `Space` or `Enter`, or tap the large button | talk (up to 5 minutes), done, stop the answer |
| `V`, or tap `Voice` | next voice; it introduces itself and is remembered |
| `H` | open or close the headphones page (keys as in the Bluetooth page) |

## Fn layer (handled by the RP2040, not by Sway)

| Keys | Action |
|---|---|
| `Fn+Q` | **Escape** — there is no dedicated Esc key |
| `Fn+X` | Home |
| `Fn+O` | F11 |
| `Fn+P` | F12 |
| `Fn++` / `Fn+-` | brightness up / down |
| `Fn+E` / `Fn+R` | volume up / down |
| `Fn+W` | mute |
| `Fn+Backspace` | Delete |

Brightness, volume and mute never reach the operating system — the RP2040
drives them directly through PWM and GPIO. They keep working no matter what the
compositor does, and for the same reason they cannot be rebound in Sway.

The Fn map published in the community firmware repositories **does not match
this unit** (it lists `Fn+E` as Escape and `Fn+R` as Home). The table above is
what was verified on this hardware.

## Two traps worth knowing

**Escape is a two-key combination.** Anything that can only be dismissed with
Escape is awkward here. That is why the launcher toggles on `CMD+D` instead of
relying on Escape — earlier, instances piled up invisibly and held an exclusive
keyboard grab, which froze every other key.

**A fullscreen window hides everything.** Both usual exits, `F11` and `Escape`,
live on the Fn layer, so the screen can look frozen when it is merely covered.
`CMD+Shift+F` always gets you out. `CMD+←/→` also work while fullscreen — one
press leaves fullscreen and switches tab together.

## Applications

| | |
|---|---|
| Terminal | `foot` — config at `~/.config/foot/foot.ini` |
| Launcher | `wofi` |
| Compositor | `sway` — config at `~/.config/sway/config` |

## Back to the stock desktop

```bash
sudo systemctl set-default graphical.target && sudo reboot
```

To return to Sway: `sudo systemctl set-default multi-user.target && sudo reboot`
