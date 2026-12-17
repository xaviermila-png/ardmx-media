#!/usr/bin/env python3
"""Servei principal de l'ARDMX Media: lectura DMX i diagnòstic inicial."""

import logging
import os
import time

import serial

from .config import llegir_config, adreca_dmx
from .dmx import LectorDMX, obrir_port
from .reproductor import Pantalla

INTERVAL_ESTAT = 10


def canals(trama, base, n=6):
    """Retorna els 6 canals ocupats pel dispositiu."""
    return [trama[index] if index < len(trama) else 0 for index in range(base, base + n)]


def lectura_segura(port_serie, obrir=obrir_port):
    """Llegeix sense deixar que una lectura temporal de la UART mati el servei."""
    try:
        return port_serie, port_serie.read(1024)
    except serial.SerialException as error:
        logging.warning("Lectura UART temporal: %s; intento reobrir el port", error)
        try:
            port_serie.close()
        except Exception:
            pass
        time.sleep(1)
        return obrir(), b""


def estat_sense_dmx(ultima_trama, ara, carta_sense_dmx, ha_rebut_dmx):
    """Retorna què ha de mostrar la pantalla segons l'arribada de DMX.

    La carta només surt sense DMX: a l'arrencada fins a la primera trama i
    després de `carta_sense_dmx` segons sense trames. Amb DMX sempre és negre
    (al subpas 2b encara no es reprodueix cap visual).
    """
    if not ha_rebut_dmx:
        return "carta"
    if carta_sense_dmx == 0:
        return "negre"
    if ultima_trama is not None and ara - ultima_trama >= carta_sense_dmx:
        return "carta"
    return "negre"


def bucle(principal=None):
    config = llegir_config()
    base = adreca_dmx(config)
    logging.info("Inici ARDMX Media; adreça DMX=%d; sortida=%s",
                 base, config.get("so", "sortida"))

    pantalla = Pantalla()
    pantalla.iniciar()

    port = obrir_port()
    lector = LectorDMX()
    anterior = None
    ultim_estat = time.monotonic()
    ult_config = time.monotonic()
    ultima_trama = None
    pantalla_carta = True  # mpv arrenca mostrant la carta
    error_pantalla = None
    ha_rebut_dmx = False

    try:
        while True:
            ara = time.monotonic()
            if ara - ult_config >= 1:
                nova_config = llegir_config()
                nova_base = adreca_dmx(nova_config)
                config = nova_config
                if nova_base != base:
                    base = nova_base
                    anterior = None
                    logging.info("Adreça DMX canviada en calent: %d", base)
                ult_config = ara

            port, dades = lectura_segura(port)
            if dades:
                for trama in lector.alimenta(dades):
                    ultima_trama = time.monotonic()
                    ha_rebut_dmx = True
                    vals = canals(trama, base)
                    if vals != anterior:
                        logging.debug("Canals DMX: %s", " ".join(str(v) for v in vals))
                        anterior = vals

            if not pantalla.viu():
                raise RuntimeError("mpv s'ha aturat; surto perquè systemd reiniciï el servei")

            ara = time.monotonic()
            carta_sense_dmx = config.getint("pantalla", "carta_sense_dmx")
            estat_visual = estat_sense_dmx(
                ultima_trama,
                ara,
                carta_sense_dmx,
                ha_rebut_dmx,
            )
            vol_carta = estat_visual == "carta"
            if vol_carta != pantalla_carta:
                try:
                    if vol_carta:
                        pantalla.mostrar_carta()
                        logging.info("Sense DMX: mostro la carta d'ajust")
                    else:
                        pantalla.mostrar_negra()
                        logging.info("DMX present: pantalla negra")
                    pantalla_carta = vol_carta
                    error_pantalla = None
                except Exception as error:
                    # S'anota una sola vegada; es reintenta a cada volta.
                    if str(error) != error_pantalla:
                        logging.error("No s'ha pogut canviar la pantalla: %s", error)
                        error_pantalla = str(error)

            ara = time.monotonic()
            if ara - ultim_estat >= INTERVAL_ESTAT:
                dt = max(ara - ultim_estat, 0.001)
                start = "-" if lector.ultim_start is None else f"0x{lector.ultim_start:02X}"
                logging.info(
                    "estat adreça=%d trames/s=%.1f errors=%d descartades=%d "
                    "breaks/s=%.1f bytes/s=%.0f start=%s",
                    base,
                    lector.n_trames / dt,
                    lector.n_errors,
                    lector.n_descartades,
                    lector.n_breaks / dt,
                    lector.n_bytes / dt,
                    start,
                )
                lector.reset_comptadors()
                ultim_estat = ara
    finally:
        try:
            pantalla.aturar()
        except Exception:
            pass
        port.close()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.makedirs("/srv/ardmx-media", exist_ok=True)
    bucle()


if __name__ == "__main__":
    main()
