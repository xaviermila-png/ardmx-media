#!/usr/bin/env python3
"""
ARDMX Video — prototip 2: el canal BASE tria el vídeo.

  valor 0      -> atura (pantalla negra)
  valor 1..N   -> reprodueix en bucle el clip N (fitxers de la carpeta, per ordre alfabètic)

Ús:  python3 dmx_video.py [carpeta_videos] [adreca_base]
     per defecte: ~/videos  i  adreça 1
"""
import json
import os
import socket
import subprocess
import sys
import time

from dmx_rx import obrir_port, trames

SOCK = "/tmp/ardmx-mpv.sock"
BLACK = "/home/xavier/ardmx-video/ardmx-black.ppm"
EXT = (".mp4", ".mkv", ".mov", ".avi", ".m4v")


def llista_clips(carpeta):
    return sorted(os.path.join(carpeta, f) for f in os.listdir(carpeta)
                  if f.lower().endswith(EXT))


def arrenca_mpv():
    if os.path.exists(SOCK):
        os.remove(SOCK)
    with open(BLACK, "w", encoding="ascii") as fitxer:
        fitxer.write("P3\n2 2\n255\n0 0 255 0 0 255\n0 0 255 0 0 255\n")
    proc = subprocess.Popen([
        "mpv", "--config=no", "--idle=yes", "--fs", "--no-osc", "--no-terminal",
        "--loop-file=inf", "--hwdec=v4l2m2m-copy",
        f"--input-ipc-server={SOCK}",
    ])
    for _ in range(100):               # esperem que mpv obri el sòcol (fins a 10 s)
        if os.path.exists(SOCK):
            break
        time.sleep(0.1)
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    c.connect(SOCK)
    ordre(c, "loadfile", BLACK, "replace")
    return proc, c


def ordre(c, *args):
    c.sendall((json.dumps({"command": list(args)}) + "\n").encode())


def main():
    carpeta = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/videos")
    base = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    clips = llista_clips(carpeta)
    print(f"{len(clips)} clips a {carpeta}:")
    for i, f in enumerate(clips, 1):
        print(f"  {i}: {os.path.basename(f)}")

    proc, c = arrenca_mpv()
    s = obrir_port()
    actual = None
    print(f"Esperant DMX al canal {base}...")
    try:
        for t in trames(s):
            v = t[base] if base < len(t) else 0
            if v == actual:
                continue
            actual = v
            if v == 0 or v > len(clips):
                print(f"C{base}={v} -> pantalla blava")
                ordre(c, "loadfile", BLACK, "replace")
            else:
                print(f"C{base}={v} -> {os.path.basename(clips[v - 1])}")
                ordre(c, "loadfile", clips[v - 1], "replace")
    except KeyboardInterrupt:
        pass
    finally:
        try:
            if proc.poll() is None:
                proc.terminate()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
