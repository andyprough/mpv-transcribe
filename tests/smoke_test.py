#!/usr/bin/env python3
"""Integration smoke test with mock external applications; no GUI required."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]

STUB = r'''#!/usr/bin/env python3
import json, os, pathlib, signal, socket, stat, sys, time
name = pathlib.Path(sys.argv[0]).name
base = pathlib.Path(os.environ["TEST_AREA"])
def write(name, value):
    (base / name).write_text(str(value), encoding="utf-8")
if name == "zenity":
    if "--file-selection" in sys.argv:
        print(os.environ["TEST_RECORDING"])
    else:
        write("dialog", " ".join(sys.argv[1:]))
elif name == "xbindkeys":
    write("hotkeys-args", json.dumps(sys.argv[1:]))
    def end(*args):
        write("hotkeys-stopped", "yes")
        sys.exit(0)
    signal.signal(signal.SIGTERM, end)
    write("hotkeys-ready", os.getpid())
    while True:
        time.sleep(.05)
elif name == "mpv":
    write("mpv-args", json.dumps(sys.argv[1:], ensure_ascii=False))
    path = next(a.split("=",1)[1] for a in sys.argv[1:] if a.startswith("--input-ipc-server="))
    try:
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    except PermissionError:
        # Some restricted CI environments forbid UNIX sockets. Use a socket
        # inode marker and capture the actual controller output in mock socat.
        os.mknod(path, stat.S_IFSOCK | 0o600)
        write("socket-marker-only", "yes")
        write("mpv-ready", "yes")
        while not (base / "stop").exists():
            time.sleep(.05)
        pathlib.Path(path).unlink(missing_ok=True)
    else:
        with server:
            server.bind(path)
            server.listen()
            server.settimeout(.1)
            write("mpv-ready", "yes")
            try:
                while not (base / "stop").exists():
                    try:
                        conn, _ = server.accept()
                    except TimeoutError:
                        continue
                    with conn, (base / "received").open("a", encoding="utf-8") as out:
                        out.write(conn.makefile().readline())
            finally:
                pathlib.Path(path).unlink(missing_ok=True)
elif name == "socat":
    path = sys.argv[-1].split(":",1)[1]
    if (base / "socket-marker-only").exists():
        assert pathlib.Path(path).is_socket()
        with (base / "received").open("a", encoding="utf-8") as out:
            out.write(sys.stdin.read())
    else:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.connect(path)
            conn.sendall(sys.stdin.buffer.read())
'''

def wait_for(path, timeout=8):
    until = time.monotonic() + timeout
    while time.monotonic() < until and not path.exists():
        time.sleep(.05)
    assert path.exists(), f"Timed out waiting for {path.name}"

with tempfile.TemporaryDirectory(prefix="mpt-") as tmp:
    area = Path(tmp)
    home = area / "test home"
    home.mkdir()
    mock = area / "mock"
    mock.mkdir()
    for name in ("mpv", "socat", "xbindkeys", "zenity"):
        path = mock / name
        path.write_text(STUB)
        path.chmod(0o755)
    config = area / "cfg"
    cache = area / "cache"
    data = area / "share"
    recording = home / "Recording： with spaces [test].m4a"
    recording.touch()
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(config),
               XDG_CACHE_HOME=str(cache), XDG_DATA_HOME=str(data),
               PATH=f"{mock}:{os.environ['PATH']}", TEST_AREA=str(area),
               TEST_RECORDING=str(recording))

    destination = home / ".local/bin"
    destination.mkdir(parents=True)
    (destination / "mpv-transcribe").write_text("earlier launcher\n")
    subprocess.run(["bash", str(ROOT / "install.sh")], env=env, check=True)
    backups = list((config / "mpv-transcribe/backups").glob("*/mpv-transcribe"))
    assert len(backups) == 1 and backups[0].read_text() == "earlier launcher\n"
    subprocess.run(["bash", str(ROOT / "install.sh")], env=env, check=True)
    assert len(list((config / "mpv-transcribe/backups").glob("*/mpv-transcribe"))) == 1
    desktop = (data / "applications/mpv-transcribe.desktop").read_text()
    assert f'Exec="{destination}/mpv-transcribe" %f' in desktop
    assert (destination / "mpv-transcribe").stat().st_mode & 0o111
    assert (destination / "mpv-transcribe-control").stat().st_mode & 0o111
    assert "/home/ap" not in (config / "mpv-transcribe/xbindkeysrc").read_text()

    launcher = str(destination / "mpv-transcribe")
    controller = str(destination / "mpv-transcribe-control")
    session = subprocess.Popen([launcher], env=env)
    try:
        wait_for(area / "mpv-ready")
        wait_for(area / "hotkeys-ready")
        args = json.loads((area / "mpv-args").read_text())
        assert args == ["--speed=0.6", "--audio-pitch-correction=yes",
                        "--force-window=yes", "--save-position-on-quit",
                        f"--input-ipc-server={cache}/mpv-transcribe/control.sock",
                        "--", str(recording)]
        assert json.loads((area / "hotkeys-args").read_text()) == [
            "-n", "-f", str(config / "mpv-transcribe/xbindkeysrc")]
        second = subprocess.run([launcher, str(recording)], env=env, timeout=5)
        assert second.returncode != 0 and "already running" in (area / "dialog").read_text()
        active_install = subprocess.run(["bash", str(ROOT / "install.sh")],
                                        env=env, timeout=5)
        assert active_install.returncode != 0
        for command in ("toggle", "back", "forward"):
            subprocess.run([controller, command], env=env, check=True, timeout=5)
        wait_for(area / "received")
        until = time.monotonic() + 4
        while len((area / "received").read_text().splitlines()) < 3 and time.monotonic() < until:
            time.sleep(.05)
        messages = [json.loads(line)["command"] for line in
                    (area / "received").read_text().splitlines()]
        assert messages == [["cycle", "pause"], ["seek", -3, "relative+exact"],
                            ["seek", 3, "relative+exact"]]
    finally:
        (area / "stop").touch()
        session.wait(timeout=8)
    assert session.returncode == 0
    wait_for(area / "hotkeys-stopped")
    subprocess.run([controller, "toggle"], env=env, check=True, timeout=5)
    if (area / "socket-marker-only").exists():
        print("NOTE: UNIX socket creation restricted; simulated transport only.")
    print("PASS: portable install, backup, reinstall, launcher, exact IPC commands, lock, cleanup.")
