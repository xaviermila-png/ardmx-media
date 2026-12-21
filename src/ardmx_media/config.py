"""Configuració de l'ARDMX Media amb valors per defecte i desament atòmic."""

import configparser
import logging
import os
import tempfile

RUTA_CONFIG = "/etc/ardmx-media/config.ini"

VALORS_PER_DEFECTE = {
    "dmx": {"adreca": "451"},
    "so": {"sortida": "i2s"},
    "general": {"carpeta": "/srv/ardmx-media"},
    "pantalla": {"carta_sense_dmx": "5"},
}

_AVISOS_REGISTRATS = set()


def avisa_unica(nivell, missatge, *args):
    clau = (missatge, args)
    if clau in _AVISOS_REGISTRATS:
        return
    _AVISOS_REGISTRATS.add(clau)
    getattr(logging, nivell)(missatge, *args)


def _configuracio_per_defecte():
    config = configparser.ConfigParser()
    config.read_dict(VALORS_PER_DEFECTE)
    return config


def llegir_config(ruta=RUTA_CONFIG):
    config = _configuracio_per_defecte()
    if not os.path.exists(ruta):
        avisa_unica("warning", "No existeix %s; faig servir els valors per defecte", ruta)
        return config

    try:
        llegit = configparser.ConfigParser()
        with open(ruta, "r", encoding="utf-8") as fitxer:
            llegit.read_file(fitxer)

        adreca = llegit.getint("dmx", "adreca", fallback=451)
        sortida = llegit.get("so", "sortida", fallback="i2s").strip().lower()
        carpeta = llegit.get("general", "carpeta", fallback="/srv/ardmx-media").strip()
        carta_sense_dmx = llegit.getint("pantalla", "carta_sense_dmx", fallback=5)

        if not 1 <= adreca <= 501:
            raise ValueError("adreça DMX fora de rang")
        if sortida not in ("i2s", "hdmi"):
            raise ValueError("sortida ha de ser i2s o hdmi")
        if not 0 <= carta_sense_dmx:
            raise ValueError("carta_sense_dmx no pot ser negativa")

        config = _configuracio_per_defecte()
        config.set("dmx", "adreca", str(adreca))
        config.set("so", "sortida", sortida)
        config.set("general", "carpeta", carpeta)
        config.set("pantalla", "carta_sense_dmx", str(carta_sense_dmx))
        return config
    except (configparser.Error, OSError, ValueError) as error:
        avisa_unica("error", "Configuració no vàlida a %s: %s; faig servir valors per defecte", ruta, error)
        return _configuracio_per_defecte()


def adreca_dmx(config):
    return config.getint("dmx", "adreca")


def guardar_config(config, ruta=RUTA_CONFIG):
    carpeta = os.path.dirname(ruta)
    os.makedirs(carpeta, exist_ok=True)

    fd, ruta_temporal = tempfile.mkstemp(prefix=".config.ini.", dir=carpeta)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fitxer:
            config.write(fitxer)
            fitxer.flush()
            os.fsync(fitxer.fileno())
        os.replace(ruta_temporal, ruta)
    except Exception:
        if os.path.exists(ruta_temporal):
            os.unlink(ruta_temporal)
        raise
