# term35

Sway setup for the Waveshare PocketTerm35, a handheld with a Raspberry Pi 5, a
3.5-inch 640x480 touchscreen and a 67-key keyboard. The device starts straight
into Sway: every application is a full-width tab, and a thin bar shows
workspaces, clock, keyboard layout and Wi-Fi. The stock Raspberry Pi OS desktop
stays installed and can be restored with one command.

The repository also holds Pocket Shell, a native chat application for this device.
Its prototype works with a language model that runs on the device itself: typed or
dictated questions, formatted answers that can be read aloud, saved conversations.
The next stage is OkaPi, a new application beside it: an agent that also uses Claude and works
on the whole device.

## Status

| Part | State |
|---|---|
| Sway session, key bindings, touch, GPU rendering | works |
| Waybar with keyboard layout indicator | works |
| English and Ukrainian layouts, Alt+Shift | works |
| On-screen keyboard with Ukrainian letters | works |
| Local language model (Gemma 4 E2B) in the menu | works |
| Full-screen launcher, opened by key or by touch | works |
| Return to the stock desktop | works, tested in both directions |
| Bluetooth page in the menu | works, tried with AirPods Pro 3 |
| Voice Demo: speak to the local model and hear the answer | works, tried with AirPods Pro 3 |
| Battery level | not available, see [Battery](#battery) |
| Pocket Shell, a chat window for the local model, with voice | prototype complete, not yet tried by hand |

Details per step are in [CHANGELOG.md](docs/CHANGELOG.md).

## Files

Plans are in [specifications/](specifications/), descriptions of what exists are in
[docs/](docs/).

| Path | Contents |
|---|---|
| [device/](device/) | configuration files from the device, same layout as the home directory |
| [CHANGELOG.md](docs/CHANGELOG.md) | every change made to the device and how to undo it |
| [KEYBINDINGS.md](docs/KEYBINDINGS.md) | keys, including the Fn layer |
| [G1_FINDINGS.md](docs/G1_FINDINGS.md) | hardware facts: display, input, battery, audio |
| [CLAUDE_CODE_BRIEF_pocketterm35_sway.md](specifications/CLAUDE_CODE_BRIEF_pocketterm35_sway.md) | plan for the Sway setup, with checks for each step |
| [VISION_pocket_shell.md](specifications/VISION_pocket_shell.md) | plan for Pocket Shell |
| [CONCEPT_agent.md](specifications/CONCEPT_agent.md) | OkaPi, the next stage: an agent and the main shell of the device. Overview and decisions |
| [UX.md](specifications/UX.md) | OkaPi: use cases and keys |
| [Design.md](specifications/Design.md) | OkaPi: the interface, with a picture of every page |
| [Architecture.md](specifications/Architecture.md) | OkaPi: processes, protocol, models, functions, approvals, monitor |
| [Testing.md](specifications/Testing.md) | OkaPi: testing strategy |
| [Deployment.md](specifications/Deployment.md) | OkaPi: installation, updates, going back |
| [Roadmap.md](specifications/Roadmap.md) | OkaPi: phases with goals, tasks and acceptance criteria |
| [pocket_shell/](pocket_shell/) | code of Pocket Shell |
| [bluetooth_page/](bluetooth_page/) | window that finds, pairs and connects Bluetooth devices |
| [voice_demo/](voice_demo/) | demo: speech to text, answer from the local model, answer read aloud |
| [tests/](tests/) | tests |

## Install

These steps are put together from the change log. They have not been run on a
fresh SD card yet.

1. Write 64-bit Raspberry Pi OS **with desktop** (Debian 13, Trixie) to the card.
   In Raspberry Pi Imager set the user, Wi-Fi and SSH with a public key.
2. Install the packages:

   ```bash
   sudo apt install sway waybar foot wofi wl-clipboard wev
   ```

3. Copy `device/.config/` into `~/.config/`. Files refer to `/home/ich`; change
   this in `sway/config` if your user name is different. Copy
   `device/.local/share/applications/chromium.desktop` to the same place in your
   home directory, or Chromium asks for a keyring password at every start. For the
   on-screen keyboard copy `device/.local/share/squeekboard/` too and run:

   ```bash
   gsettings set org.gnome.desktop.input-sources sources "[('xkb', 'ua'), ('xkb', 'us')]"
   gsettings set sm.puri.Squeekboard scale-in-horizontal-screen-orientation 2.0
   ```
4. Append the block marked `Sway migration` from `device/.profile` to your
   `~/.profile`. Keep its conditions: `~/.profile` also runs on SSH logins, and
   without them every login would try to start Sway.
5. Turn on console autologin in `raspi-config`, then:

   ```bash
   sudo systemctl set-default multi-user.target && sudo reboot
   ```

If SSH refuses to connect after the card was rewritten, the host key has changed.
Run `ssh-keygen -R <device-ip>` first.

### Bluetooth page (optional)

```bash
sudo apt install gir1.2-gtk-4.0 python3-gi
mkdir -p ~/pocket-shell && cp -r bluetooth_page ~/pocket-shell/
```

Then copy `device/.local/share/applications/bluetooth.desktop` to
`~/.local/share/applications/` and correct the path in its `Exec` line.

### Local language model (optional)

Needs about 3.5 GB of disk space. Measured on the 4 GB Pi 5: 8.5 tokens/s, up to
1.6 GB of memory.

```bash
mkdir -p ~/llm/models && python3 -m venv ~/llm/venv
~/llm/venv/bin/pip install litert-lm
curl -L -o ~/llm/models/gemma-4-E2B-it.litertlm \
  https://huggingface.co/litert-community/gemma-4-E2B-it-litert-lm/resolve/main/gemma-4-E2B-it.litertlm
```

Then copy `device/llm/chat.sh` to `~/llm/` and
`device/.local/share/applications/llm-chat.desktop` to
`~/.local/share/applications/`, and correct the path in its `Exec` line.

### Pocket Shell (optional)

Needs the Bluetooth page and the local language model from above.

```bash
sudo apt install --no-install-recommends gir1.2-adw-1 rhvoice rhvoice-ukrainian rhvoice-english
cp -r pocket_shell ~/pocket-shell/
```

Then copy `device/.local/share/applications/pocket-shell.desktop` to
`~/.local/share/applications/` and correct the path in its `Exec` line.
Conversations are kept in `~/.local/share/pocket-shell/conversations/`, one text file
for each, and settings in `~/.config/pocket-shell/settings.json`.

### Voice Demo (optional)

Needs the Bluetooth page and the local language model from above.

```bash
sudo apt install --no-install-recommends rhvoice rhvoice-ukrainian rhvoice-english
cp -r pocket_shell voice_demo ~/pocket-shell/
```

Then copy `device/.local/share/applications/voice-demo.desktop` to
`~/.local/share/applications/` and correct the path in its `Exec` line. The language
is set at the top of `voice_demo/app.py`, the voice with a button in the window.

## Return to the stock desktop

```bash
sudo systemctl set-default graphical.target && sudo reboot
```

The desktop asks for your password if its autologin is off. Back to Sway: the same
command with `multi-user.target`.

## Battery

The bar shows no battery level, because the device does not report one to the
system: there is no power supply entry in Linux, no fuel gauge on the I2C bus, and
the keyboard controller's firmware does not measure the battery. Only the LEDs on
the device show the charge.

Two other ways were considered and not taken:

1. **Low-voltage warning** from `vcgencmd get_throttled`. It reports a drop of the
   supply voltage, not the charge, and could be mistaken for a battery level.
2. **Own firmware for the keyboard controller** (RP2040), if the battery is wired to
   one of its analog inputs, which is not known. A failed flash leaves the device
   without a keyboard.

## License

[MIT](LICENSE)
