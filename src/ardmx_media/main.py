#!/usr/bin/env python3
"""Servei principal de l'ARDMX Media: lectura DMX i diagnòstic inicial."""

import logging
import os
import time

from .config import llegir_config, adreca_dmx
from .dmx import LectorDMX, obrir_port

INTERVAL_ESTAT = 10


def canals(trama, base, n=6):
    """Retorna els 6 canals ocupats pel dispositiu."""
    return [trama[index] if index < len(trama) else 0 for index in range(base, base + n)]


def bucle(principal=None):
    config = llegir_config()
    base = adreca_dmx(config)
    logging.info("Inici ARDMX Media; adreça DMX=%d; sortida=%s",
                 base, config.get("so", "sortida"))

    port = obrir_port()
    lector = LectorDMX()
    anterior = None
    ultim_estat = time.monotonic()
    ult_config = time.monotonic()

    try:
        while True:
            ara = time.monotonic()
            if ara - ult_config >= 1:
                nova_config = llegir_config()
                nova_base = adreca_dmx(nova_config)
                if nova_base != base:
                    base = nova_base
                    anterior = None
                    logging.info("Adreça DMX canviada en calent: %d", base)
                ult_config = ara

            dades = port.read(1024)
            if dades:
                for trama in lector.alimenta(dades):
                    vals = canals(trama, base)
                    if vals != anterior:
                        logging.info("Canals DMX: %s", " ".join(str(v) for v in vals))
                        anterior = vals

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
        port.close()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.makedirs("/srv/ardmx-media", exist_ok=True)
    bucle()


if __name__ == "__main__":
    main()
