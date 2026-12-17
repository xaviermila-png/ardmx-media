#!/usr/bin/env python3
"""Superfície de pantalla i carta d'ajust de l'ARDMX Media."""

import json
import os
import socket
import subprocess
import time

RUTA_NEGRA = "/var/lib/ardmx-media/negra.ppm"
RUTA_CARTA = "/opt/ardmx-media/carta.png"
RUTA_SOCL = "/run/ardmx-media/mpv.sock"


def arguments_mpv(ruta_carta=RUTA_CARTA, ruta_socl=RUTA_SOCL):
    """Construeix les opcions del reproductor DRM permanent."""
    return [
        "mpv",
        "--config=no",
        "--vo=drm",
        "--drm-connector=HDMI-A-1",
        "--fs",
        "--image-display-duration=inf",
        "--idle=yes",
        "--no-osc",
        "--osd-level=0",
        "--no-terminal",
        "--audio=no",
        "--hwdec=v4l2m2m-copy",
        f"--input-ipc-server={ruta_socl}",
        ruta_carta,
    ]


class Pantalla:
    def __init__(self, ruta_negra=RUTA_NEGRA, ruta_carta=RUTA_CARTA,
                 ruta_socl=RUTA_SOCL):
        self.ruta_negra = ruta_negra
        self.ruta_carta = ruta_carta
        self.ruta_socl = ruta_socl
        self.proc = None
        self.connexio = None

    def generar_negra(self):
        os.makedirs(os.path.dirname(self.ruta_negra), exist_ok=True)
        with open(self.ruta_negra, "w", encoding="ascii") as fitxer:
            fitxer.write("P3\n16 16\n255\n")
            fitxer.write(("0 0 0 " * 256).strip() + "\n")

    def iniciar(self):
        self.generar_negra()
        if not os.path.isfile(self.ruta_carta):
            raise FileNotFoundError(f"No existeix la carta d'ajust: {self.ruta_carta}")
        if os.path.exists(self.ruta_socl):
            os.unlink(self.ruta_socl)

        self.proc = subprocess.Popen(arguments_mpv(self.ruta_carta, self.ruta_socl))

        for _ in range(100):
            if os.path.exists(self.ruta_socl):
                break
            if self.proc.poll() is not None:
                raise RuntimeError(f"mpv ha sortit amb codi {self.proc.returncode}")
            time.sleep(0.05)

        if not os.path.exists(self.ruta_socl):
            self.proc.terminate()
            raise RuntimeError("mpv no ha creat el sòcol IPC")

        self.connexio = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.connexio.connect(self.ruta_socl)
        except Exception:
            self.proc.terminate()
            self.connexio.close()
            self.connexio = None
            raise

    def viu(self):
        """Indica si el procés mpv continua en marxa."""
        return self.proc is not None and self.proc.poll() is None

    def ordre(self, *args):
        if self.connexio is None:
            raise RuntimeError("Pantalla no està iniciada")
        missatge = json.dumps({"command": list(args)}) + "\n"
        self.connexio.sendall(missatge.encode("utf-8"))

    def mostrar_negra(self):
        self.ordre("loadfile", self.ruta_negra, "replace")

    def mostrar_carta(self):
        self.ordre("loadfile", self.ruta_carta, "replace")

    def aturar(self):
        if self.connexio is not None:
            try:
                self.connexio.close()
            except Exception:
                pass
            self.connexio = None
        if self.proc is not None:
            try:
                if self.proc.poll() is None:
                    self.proc.terminate()
            except Exception:
                pass
            self.proc = None
