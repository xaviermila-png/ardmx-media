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

EXTENSIONS_FOTO = (".jpg", ".png")
# La GPU de la Zero 2W (VideoCore IV) no admet textures de més de 2048 px:
# una foto més gran es veu amb els colors trencats. Les fotos es redueixen
# per CPU (un sol cop, és una imatge fixa) a 1920x1080 com a màxim, sense
# deformar-les. L'opció és només per a aquest fitxer: no afecta els vídeos.
OPCIONS_FOTO = "vf=[lavfi=[scale=1920:1080:force_original_aspect_ratio=decrease]]"


def arguments_mpv(ruta_carta=RUTA_CARTA, ruta_socl=RUTA_SOCL):
    """Construeix les opcions del reproductor DRM permanent."""
    return [
        "mpv",
        "--config=no",
        # vo=gpu sobre DRM/KMS (sense compositor): la GPU escala i converteix els
        # colors. Amb --vo=drm la conversió es fa per CPU i un vídeo 1080p30
        # perd la meitat de les imatges a la Zero 2W.
        "--vo=gpu",
        "--gpu-context=drm",
        "--drm-connector=HDMI-A-1",
        "--fs",
        "--image-display-duration=inf",
        "--loop-file=inf",
        "--idle=yes",
        "--no-osc",
        "--osd-level=0",
        "--no-terminal",
        "--audio-display=no",
        # Descodificació per CPU: v4l2m2m-copy copia cada imatge i perd frames
        # (mesurat el 18/12/2026: 1080p30 sense pèrdues amb --hwdec=no, ~165 % CPU).
        "--hwdec=no",
        f"--input-ipc-server={ruta_socl}",
        ruta_carta,
    ]


def ordre_fitxer(ruta):
    """Ordre IPC per carregar un fitxer; les fotos amb el filtre de reducció."""
    if os.path.splitext(ruta)[1].lower() in EXTENSIONS_FOTO:
        # loadfile <fitxer> <mode> <índex> <opcions> (mpv >= 0.38)
        return ["loadfile", ruta, "replace", -1, OPCIONS_FOTO]
    return ["loadfile", ruta, "replace"]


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
        # Els esdeveniments de mpv (un per volta de bucle, etc.) no es fan servir:
        # sense desactivar-los omplirien el sòcol perquè ningú no els llegeix.
        self.ordre("disable_event", "all")

    def viu(self):
        """Indica si el procés mpv continua en marxa."""
        return self.proc is not None and self.proc.poll() is None

    def ordre(self, *args):
        if self.connexio is None:
            raise RuntimeError("Pantalla no està iniciada")
        self._buida()
        missatge = json.dumps({"command": list(args)}) + "\n"
        self.connexio.sendall(missatge.encode("utf-8"))

    def _buida(self):
        """Descarta les respostes pendents de mpv sense bloquejar."""
        while True:
            try:
                dades = self.connexio.recv(4096, socket.MSG_DONTWAIT)
            except (BlockingIOError, InterruptedError):
                return
            if not dades:
                raise ConnectionError("mpv ha tancat el sòcol IPC")

    def mostrar_negra(self):
        self.ordre("loadfile", self.ruta_negra, "replace")

    def mostrar_carta(self):
        self.ordre("loadfile", self.ruta_carta, "replace")

    def mostrar_fitxer(self, ruta):
        """Carrega un vídeo (en bucle per --loop-file) o una foto (fixa)."""
        self.ordre(*ordre_fitxer(ruta))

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
