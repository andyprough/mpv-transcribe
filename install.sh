#!/bin/bash
# Install for the current user; no root privileges required.
set -euo pipefail

if [ "$(id -u)" -eq 0 ]; then
    echo "Run this installer as your normal desktop user, not with sudo." >&2
    exit 1
fi

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
bin_dir="$HOME/.local/bin"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/mpv-transcribe"
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
cache="${XDG_CACHE_HOME:-$HOME/.cache}/mpv-transcribe"

missing=()
for command in mpv socat xbindkeys zenity flock; do
    command -v "$command" >/dev/null 2>&1 || missing+=("$command")
done
if [ "${#missing[@]}" -ne 0 ]; then
    printf 'Missing required commands: %s\n' "${missing[*]}" >&2
    echo "On MX Linux/Debian: sudo apt install mpv socat xbindkeys zenity util-linux" >&2
    exit 1
fi

# Guard against updating scripts in use by an existing transcription session.
install -d -m 700 "$cache"
exec 9>"$cache/session.lock"
if ! flock -n 9; then
    echo "Close the current mpv Transcription session and rerun the installer." >&2
    exit 1
fi

mkdir -p "$bin_dir" "$data_dir" "$config_dir"

# Quoted absolute Exec path avoids relying on the desktop's PATH.
# Handle spaces in conventional HOME paths; reject unusual characters that
# would require additional Desktop Entry escaping.
launcher="$bin_dir/mpv-transcribe"
case "$launcher" in
    *\\*|*\"*|*\$*|*\`*|*%*|*$'\n'*|*$'\r'*|*$'\t'*)
        echo "This HOME path contains unsupported Desktop Entry characters." >&2
        exit 1 ;;
esac

desktop_tmp=$(mktemp)
trap 'rm -f -- "$desktop_tmp"' EXIT
cat > "$desktop_tmp" <<DESKTOP
[Desktop Entry]
Name=mpv Transcription
Comment=Transcribe audio and video recordings with global hotkeys
Exec="$launcher" %f
TryExec=$launcher
Icon=mpv
Terminal=false
Type=Application
Categories=AudioVideo;Audio;Video;
MimeType=audio/mp4;audio/x-m4a;audio/mpeg;audio/wav;audio/x-wav;audio/flac;audio/ogg;audio/aac;audio/x-matroska;video/mp4;video/x-matroska;video/webm;video/quicktime;video/x-msvideo;video/mpeg;
DESKTOP

if command -v desktop-file-validate >/dev/null 2>&1; then
    # Validator also checks the suffix, so use a temporary directory.
    validation_dir=$(mktemp -d)
    cp -- "$desktop_tmp" "$validation_dir/mpv-transcribe.desktop"
    if ! desktop-file-validate "$validation_dir/mpv-transcribe.desktop"; then
        rm -rf -- "$validation_dir"
        echo "Desktop entry validation failed." >&2
        exit 1
    fi
    rm -rf -- "$validation_dir"
fi

backup=""
install_one() {
    local src=$1 dest=$2 mode=$3 label=$4
    # Back up earlier hand-made installations or changed customizations.
    if [ -e "$dest" ] && ! cmp -s -- "$src" "$dest"; then
        if [ -z "$backup" ]; then
            mkdir -p "$config_dir/backups"
            backup=$(mktemp -d "$config_dir/backups/install-XXXXXXXX")
        fi
        cp -p -- "$dest" "$backup/$label"
    fi
    install -m "$mode" -- "$src" "$dest"
}

install_one "$here/bin/mpv-transcribe" "$launcher" 755 mpv-transcribe
install_one "$here/bin/mpv-transcribe-control" "$bin_dir/mpv-transcribe-control" 755 mpv-transcribe-control
install_one "$here/config/xbindkeysrc" "$config_dir/xbindkeysrc" 644 xbindkeysrc
install_one "$desktop_tmp" "$data_dir/mpv-transcribe.desktop" 644 mpv-transcribe.desktop

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$data_dir" || echo "Installed; the file manager may need a restart."
fi

printf '\nInstalled mpv Transcription for %s.\n' "$(id -un)"
if [ -n "$backup" ]; then
    printf 'Previous files backed up to: %s\n' "$backup"
fi
printf 'Launch from the application menu, or run:\n  "%s"\n' "$launcher"
