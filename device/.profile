# ~/.profile: executed by the command interpreter for login shells.
# This file is not read by bash(1), if ~/.bash_profile or ~/.bash_login
# exists.
# see /usr/share/doc/bash/examples/startup-files for examples.
# the files are located in the bash-doc package.

# the default umask is set in /etc/profile; for setting the umask
# for ssh logins, install and configure the libpam-umask package.
#umask 022

# if running bash
if [ -n "$BASH_VERSION" ]; then
    # include .bashrc if it exists
    if [ -f "$HOME/.bashrc" ]; then
	. "$HOME/.bashrc"
    fi
fi

# set PATH so it includes user's private bin if it exists
if [ -d "$HOME/bin" ] ; then
    PATH="$HOME/bin:$PATH"
fi

# set PATH so it includes user's private bin if it exists
if [ -d "$HOME/.local/bin" ] ; then
    PATH="$HOME/.local/bin:$PATH"
fi

# --- Sway migration (term35 project), 2026-09-09 ---
# Start Sway only on the physical console tty1, never over SSH.
# Guard: XDG_VTNR is set by PAM for console logins and unset for SSH.
# Deliberately NOT "exec sway": if Sway fails, this drops to a normal shell
# on tty1 instead of exiting the login shell and causing an agetty respawn
# loop. Diagnostics land in ~/sway.log.
# Reverse: delete this block (backup: ~/sway-migration-backup/.profile).
# The boot target is checked too: tty1 logs in automatically even when the stock
# desktop is selected (graphical.target), and Sway must not start next to it.
if [ -z "$WAYLAND_DISPLAY" ] && [ "$XDG_VTNR" = "1" ] && [ "$(tty)" = "/dev/tty1" ] &&
   [ "$(systemctl get-default)" = "multi-user.target" ]; then
    # Pi 5 splits rendering (v3d, card0/renderD128) from display (vc4, card1).
    # Without this wlroots advertises card1 to clients as the dmabuf main
    # device; vc4 cannot render, so every GL client silently falls back to
    # llvmpipe software rendering. Backup: ~/.profile.bak-gpu
    export WLR_RENDER_DRM_DEVICE=/dev/dri/renderD128
    sway > ~/sway.log 2>&1
fi
# --- end Sway migration ---
