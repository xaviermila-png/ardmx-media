#!/usr/bin/env python3
"""Servei principal de l'ARDMX Media: lectura DMX, 12 canals i capa d'imatge."""

import json
import logging
import os
import tempfile
import time

import serial

from .canals import EstatCanals, canals, durada_fos
from .config import avisa_unica, llegir_config, adreca_dmx
from .continguts import llista_visuals
from .dmx import LectorDMX, obrir_port
from .imatge import CapaImatge, FosImatge
from .reproductor import Pantalla

INTERVAL_ESTAT = 10
# Estat en directe per a ardmx-media-monitor: a /run (memòria), mai a la SD.
RUTA_ESTAT = "/run/ardmx-media-estat/estat.json"
INTERVAL_PUBLICACIO = 0.25


def publicar_estat(dades, ruta=RUTA_ESTAT):
    """Desa l'estat en directe de manera atòmica (fitxer temporal i rename)."""
    carpeta = os.path.dirname(ruta)
    try:
        fd, temporal = tempfile.mkstemp(dir=carpeta, prefix=".estat-")
        with os.fdopen(fd, "w", encoding="utf-8") as fitxer:
            json.dump(dades, fitxer, ensure_ascii=False)
        os.chmod(temporal, 0o644)
        os.replace(temporal, ruta)
    except OSError as error:
        avisa_unica("warning", "No puc publicar l'estat per al monitor a %s: %s", carpeta, error)


# Canvi mínim de brillantor o volum (sobre 1) per enviar una ordre nova a l'mpv:
# 1/1000 és més fi que un pas de DMX (1/255) i evita ordres repetides.
PAS_NIVELL = 0.001


def nivells_imatge(a_mostrar, factor, brillantor, volum_video):
    """Brillantor i volum (0..1) que s'han d'aplicar a l'mpv.

    Al visual se li aplica Base+2 i Base+4 multiplicats pel factor del fos.
    La carta d'ajust es veu sempre sencera i en silenci.
    """
    if a_mostrar[0] == "carta":
        return 1.0, 0.0
    brillantor = 255 if brillantor is None else brillantor
    volum_video = 255 if volum_video is None else volum_video
    return (round(brillantor / 255 * factor, 4), round(volum_video / 255 * factor, 4))


def text_valor(valor):
    return "-" if valor is None else str(valor)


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
    (el contingut el decideix `pantalla_desitjada`).
    """
    if not ha_rebut_dmx:
        return "carta"
    if carta_sense_dmx == 0:
        return "negre"
    if ultima_trama is not None and ara - ultima_trama >= carta_sense_dmx:
        return "carta"
    return "negre"


def pantalla_desitjada(estat_dmx, visual, visuals):
    """Decideix què ha de mostrar la pantalla.

    Retorna ("carta", None), ("negre", None) o ("fitxer", ruta).
    - Sense DMX (`estat_dmx` == "carta"): carta d'ajust.
    - Visual 0, encara sense valor estable (None) o sense fitxer: negre.
    - Visual amb fitxer: el vídeo en bucle o la foto fixa.
    """
    if estat_dmx == "carta":
        return ("carta", None)
    ruta = visuals.get(visual) if visual else None
    if ruta is None:
        return ("negre", None)
    return ("fitxer", ruta)


def bucle(principal=None):
    config = llegir_config()
    base = adreca_dmx(config)
    logging.info("Inici ARDMX Media; adreça DMX=%d; sortida=%s",
                 base, config.get("so", "sortida"))

    visuals = llista_visuals(config.get("general", "carpeta"))

    pantalla = Pantalla(sortida_so=config.get("so", "sortida"))
    pantalla.iniciar()

    port = obrir_port()
    lector = LectorDMX()
    estat_canals = EstatCanals()
    anterior = None
    ult_publicacio = 0.0
    ultim_estat = time.monotonic()
    ult_config = time.monotonic()
    ultima_trama = None
    ha_rebut_dmx = False
    capa_imatge = CapaImatge(pantalla)
    fos_imatge = FosImatge()
    # Últims valors enviats a l'mpv (None = encara no s'han enviat).
    brillantor_enviada = None
    volum_enviat = None
    error_pantalla = None
    visual_estable = None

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
                    estat_canals.reinicia()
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
                    estat_canals.alimenta(vals)

            if estat_canals.visual != visual_estable:
                visual_estable = estat_canals.visual
                logging.debug("Visual estable: %s", visual_estable)
                if visual_estable and visual_estable not in visuals:
                    logging.warning("Visual %d inexistent: pantalla negra", visual_estable)

            if not pantalla.viu():
                raise RuntimeError("mpv s'ha aturat; surto perquè systemd reiniciï el servei")

            ara = time.monotonic()
            carta_sense_dmx = config.getint("pantalla", "carta_sense_dmx")
            estat_dmx = estat_sense_dmx(ultima_trama, ara, carta_sense_dmx, ha_rebut_dmx)
            objectiu = pantalla_desitjada(estat_dmx, visual_estable, visuals)
            mode_imatge = estat_canals.valor("mode_imatge")
            durada = durada_fos(estat_canals.valor("fos_imatge") or 0)
            a_mostrar, factor = fos_imatge.actualitza(ara, objectiu, durada)
            brillantor, volum = nivells_imatge(
                a_mostrar, factor,
                estat_canals.valor("brillantor"), estat_canals.valor("volum_video"))
            try:
                # La brillantor s'envia abans de carregar el fitxer nou: si el fos
                # és a 0, el fitxer no apareix de cop abans del fos d'entrada.
                if brillantor_enviada is None or abs(brillantor - brillantor_enviada) >= PAS_NIVELL \
                        or (brillantor != brillantor_enviada and brillantor in (0.0, 1.0)):
                    pantalla.posar_brillantor(brillantor)
                    brillantor_enviada = brillantor
                if volum_enviat is None or abs(volum - volum_enviat) >= PAS_NIVELL \
                        or (volum != volum_enviat and volum in (0.0, 1.0)):
                    pantalla.posar_volum(volum)
                    volum_enviat = volum
                if capa_imatge.actualitza(a_mostrar, mode_imatge):
                    if capa_imatge.mostrant[0] == "carta":
                        logging.info("Sense DMX: mostro la carta d'ajust")
                    else:
                        logging.debug("Pantalla: %s (mode %s)", capa_imatge.mostrant[1] or
                                      capa_imatge.mostrant[0], capa_imatge.mode)
                error_pantalla = None
            except Exception as error:
                # S'anota una sola vegada; es reintenta a cada volta.
                if str(error) != error_pantalla:
                    logging.error("No s'ha pogut canviar la pantalla: %s", error)
                    error_pantalla = str(error)

            ara = time.monotonic()
            mostrant = capa_imatge.mostrant
            text_pantalla = mostrant[0] if mostrant[0] != "fitxer" else (
                f"{os.path.basename(mostrant[1])} ({capa_imatge.mode})")
            if ara - ult_publicacio >= INTERVAL_PUBLICACIO:
                publicar_estat({
                    "t": time.time(),
                    "adreca": base,
                    "rebut_dmx": ha_rebut_dmx,
                    "edat_trama": None if ultima_trama is None else round(ara - ultima_trama, 2),
                    "crus": estat_canals.crus,
                    "valors": estat_canals.resum(),
                    "totals": lector.totals(),
                    "ultim_start": lector.ultim_start,
                    "pantalla": text_pantalla,
                })
                ult_publicacio = ara

            if ara - ultim_estat >= INTERVAL_ESTAT:
                dt = max(ara - ultim_estat, 0.001)
                start = "-" if lector.ultim_start is None else f"0x{lector.ultim_start:02X}"
                v = {nom: text_valor(valor) for nom, valor in estat_canals.resum().items()}
                logging.info(
                    "estat adreça=%d trames/s=%.1f errors=%d descartades=%d "
                    "breaks/s=%.1f bytes/s=%.0f start=%s "
                    "visual=%s mode=%s brillantor=%s volum_video=%s "
                    "audio=%s mode_so=%s volum_so=%s "
                    "efecte=%s mode_efecte=%s volum_efectes=%s pantalla=%s",
                    base,
                    lector.n_trames / dt,
                    lector.n_errors,
                    lector.n_descartades,
                    lector.n_breaks / dt,
                    lector.n_bytes / dt,
                    start,
                    v["visual"], v["mode_imatge"], v["brillantor"], v["volum_video"],
                    v["audio"], v["mode_so"], v["volum_so"],
                    v["efecte"], v["mode_efecte"], v["volum_efectes"],
                    text_pantalla,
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
