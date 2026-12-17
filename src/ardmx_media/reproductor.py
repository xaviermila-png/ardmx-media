#!/usr/bin/env python3
"""Superfície de pantalla i carta d'ajust de l'ARDMX Media."""

import json
import os
import socket
import subprocess
import time

from PIL import Image, ImageDraw, ImageFont

RUTA_NEGRA = "/var/lib/ardmx-media/negra.ppm"
RUTA_CARTA = "/var/lib/ardmx-media/carta-ajust.png"
RUTA_SOCL = "/run/ardmx-media/mpv.sock"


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
        imatge = Image.new("RGB", (16, 16), (0, 0, 0))
        imatge.save(self.ruta_negra, format="PPM")

    def generar_carta(self, adreca, trames_s=None, sortida="hdmi",
                      ip="--", clips=0, efectes=0, errors="cap",
                      amb_senyal=False):
        os.makedirs(os.path.dirname(self.ruta_carta), exist_ok=True)
        amplada, alcada = 1920, 1080
        imatge = Image.new("RGB", (amplada, alcada), (25, 55, 82))
        dibuix = ImageDraw.Draw(imatge)
        try:
            lletra_gran = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 72)
            lletra = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 38)
        except OSError:
            lletra_gran = ImageFont.load_default()
            lletra = ImageFont.load_default()

        dibuix.rectangle((80, 80, amplada - 80, alcada - 80), fill=(20, 33, 48), outline=(235, 198, 64), width=8)
        dibuix.text((150, 150), "ARDMX Media 1.0.0", fill=(255, 255, 255), font=lletra_gran)
        dibuix.text((150, 300), f"Adreça DMX {adreca} · canals {adreca}–{adreca + 5}", fill=(255, 255, 255), font=lletra)
        estat = f"Rebent DMX · {trames_s:.1f} trames/s" if amb_senyal else "Sense senyal DMX"
        dibuix.text((150, 380), estat, fill=(255, 255, 255), font=lletra)
        dibuix.text((150, 460), f"IP: {ip}", fill=(255, 255, 255), font=lletra)
        dibuix.text((150, 540), f"Clips: {clips} · Efectes: {efectes}", fill=(255, 255, 255), font=lletra)
        dibuix.text((150, 620), f"So: {sortida}", fill=(255, 255, 255), font=lletra)
        dibuix.text((150, 700), f"Continguts amb errors: {errors}", fill=(255, 255, 255), font=lletra)
        imatge.save(self.ruta_carta, format="PNG")

    def iniciar(self):
        self.generar_negra()
        if os.path.exists(self.ruta_socl):
            os.unlink(self.ruta_socl)

        self.proc = subprocess.Popen([
            "mpv", "--config=no", "--idle=yes", "--fs", "--no-osc", "--no-terminal",
            "--audio=no", "--hwdec=v4l2m2m-copy",
            f"--input-ipc-server={self.ruta_socl}",
        ])

        for _ in range(100):
            if os.path.exists(self.ruta_socl):
                break
            time.sleep(0.05)

        if not os.path.exists(self.ruta_socl):
            raise RuntimeError("mpv no ha creat el sòcol IPC")

        self.connexio = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.connexio.connect(self.ruta_socl)
        self.ordre("loadfile", self.ruta_negra, "replace")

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
