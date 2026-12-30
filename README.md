# mpv Transcription

**Version 0.1.0 — lightweight, local transcription playback for GNU/Linux**

A small wrapper around mpv, socat and xbindkeys for manually transcribing audio
and video while typing in LibreOffice Writer or another editor. It does not
perform speech-to-text. There are no office extensions, cloud services, or
additional playback engines.

The original three-hotkey setup was tested successfully on MX Linux. This
portable package targets X11 desktop sessions, including MX Linux/Xfce. The
packaging has a mock integration test; an actual X11 audio/video playback test
on each target computer is still recommended.

## Controls

| Key | Action |
| --- | --- |
| Alt+Z | Global play/pause |
| Alt+X | Global rewind three seconds |
| Alt+A | Global forward three seconds |
| `[` | Slow down by about 10% (when mpv has focus) |
| `]` | Speed up by 10% (when mpv has focus) |
| Backspace | Normal playback speed (when mpv has focus) |

The initial speed is 0.6×, with pitch correction enabled. Three seconds of
recording corresponds to five seconds of listening at 0.6×.
Normal mpv "watch later" behavior saves position on a normal quit, not necessarily
after an abrupt crash. mpv may also restore other saved playback properties.

## Install on MX Linux / Debian

In a terminal on the **computer where you want to transcribe**:

```sh
sudo apt update
sudo apt install mpv socat xbindkeys zenity util-linux desktop-file-utils
```

After the repository has been created at the proposed GitHub address:

```sh
git clone https://github.com/andyprough/mpv-transcribe.git
cd mpv-transcribe
bash install.sh
```

For a private repository, authorize GitHub CLI first and use
`gh repo clone andyprough/mpv-transcribe` instead of the HTTPS clone command.
Git/GitHub CLI is only needed to fetch the source, not to run the launcher.
You can alternatively transfer the source archive and run the same installer
from the extracted folder.

Run the installer as your ordinary desktop user, not with sudo. It uses your
home directory rather than any fixed Linux username, and backs up differing
existing files before replacing them. It does not modify the system mpv
configuration, associate files by default, or install an autostart service.

### If you used the original hand-made setup

Close the old transcription instance of mpv before installing.
Check whether a manually started xbindkeys daemon remains:

```sh
pgrep -af xbindkeys
```

If you see the dedicated earlier instance referencing
`/home/yourname/.config/mpv-transcribe/xbindkeysrc`, stop **only that
instance** with `kill PID` (substitute its actual process ID). Do not stop
unrelated xbindkeys processes. The new launcher starts and stops its own
instance automatically. If the old installer was set to start at login,
remove that particular startup entry too.

## Use

- Open **mpv Transcription** from the Multimedia application menu.
- Choose any supported local audio or video file.
- Alternatively, right-click a recording and select **Open With → mpv Transcription**
  if your file manager shows it, or run:

```sh
~/.local/bin/mpv-transcribe
~/.local/bin/mpv-transcribe "/path/to/recording.m4a"
```

Focus LibreOffice Writer or your other editor. The three global shortcuts
should control the recording without moving focus. The brackets and Backspace
work in the mpv window. Close mpv when finished and the global bindings are
released. Your normal mpv command and application menu entry remain available.

Only one transcription session is allowed at a time; ordinary mpv instances
can coexist. No special media conversion should be necessary for formats your
installed mpv supports.

## Update

Close the transcription session, then from the cloned repository:

```sh
git pull --ff-only
bash install.sh
```

If the installer reports a backup, it contains prior differing scripts or
configuration, including customized hotkeys. Compare and restore individual
files if desired. The installer installs the repository's current hotkeys.

## Troubleshooting

- **No global shortcuts:** verify that the desktop session uses X11
  (`echo "$XDG_SESSION_TYPE"` is often `x11`). xbindkeys does not provide
  reliable native global shortcuts on Wayland. Check for conflicting window
  manager or other xbindkeys assignments.
- **No menu entry:** run `~/.local/bin/mpv-transcribe` directly; some desktop
  environments need a menu refresh or a new login.
- **Test the control path:** while transcription mode is running, execute
  `~/.local/bin/mpv-transcribe-control toggle` from a terminal. It should
  pause/resume without focusing mpv.
- **No sound or inability to open a file:** try ordinary mpv on that recording
  first to separate player/codec issues from global shortcut issues.
- **Playback position:** mpv's normal resume data is reused; no separate audio
  recording or notes database is created. If playback ends normally or mpv
  cannot write state, it might not resume as expected.
- **System compatibility:** a UNIX socket is confined to the dedicated private
  cache directory. There are no network-facing services. Keep a single
  transcription session, and use a local, trusted account.

## Installed files

Default locations (XDG configuration, cache and data directory overrides
are respected):

- `~/.local/bin/mpv-transcribe`
- `~/.local/bin/mpv-transcribe-control`
- `~/.config/mpv-transcribe/xbindkeysrc`
- `~/.local/share/applications/mpv-transcribe.desktop`
- `~/.cache/mpv-transcribe/` (runtime socket and lock)
- `~/.config/mpv-transcribe/backups/` (only if earlier files differed)

Portable source files are separate from installed settings, resume state and
recordings. The package never uploads media or writes to the original audio
or video file.

## Uninstall

Close the session. Remove the installed launcher, controller and desktop entry
only if you no longer need them. For the default XDG locations:

```sh
rm -f ~/.local/bin/mpv-transcribe \
      ~/.local/bin/mpv-transcribe-control \
      ~/.local/share/applications/mpv-transcribe.desktop
```

You may keep the configuration and backups for later reinstallation. Removing
them is optional; inspect them first. mpv and its usual playback data are not
removed. If using overridden XDG paths, adjust the commands accordingly.

## Tests

```sh
python3 tests/smoke_test.py
```

This uses simulated mpv, xbindkeys, socat and zenity programs with a local UNIX socket and real file lock. In restricted environments
that disallow UNIX sockets, it uses a socket inode marker and simulated transport instead. It checks installer behavior, portable paths,
quoted filenames, playback launch options, the three JSON commands, rejection
of a second session, and shortcut process cleanup. It does not test actual
audio, graphical key grabs, or a real desktop session.

## License

MIT (see LICENSE). mpv and the other external tools are installed separately
under their own licenses.
