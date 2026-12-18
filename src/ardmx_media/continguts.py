"""Llistes de continguts numerats pel prefix del nom del fitxer."""

import logging
import os
import re

EXTENSIONS_VISUAL = {".mp4": "video", ".jpg": "foto", ".png": "foto"}

_PREFIX = re.compile(r"^(\d+)")


def llista_numerada(carpeta, extensions):
    """Retorna {número: ruta} dels fitxers de `carpeta` amb número al principi.

    - Un fitxer sense número al principi s'ignora i s'anota al registre.
    - Si dos fitxers tenen el mateix número, es fa servir el primer per ordre
      alfabètic i s'anota un avís.
    - Només es tenen en compte les extensions indicades (sense distingir
      majúscules) i els números 1..255.
    """
    resultat = {}
    try:
        noms = sorted(os.listdir(carpeta))
    except OSError as error:
        logging.warning("No puc llegir la carpeta %s: %s", carpeta, error)
        return resultat

    for nom in noms:
        ruta = os.path.join(carpeta, nom)
        if nom.startswith(".") or not os.path.isfile(ruta):
            continue
        if os.path.splitext(nom)[1].lower() not in extensions:
            logging.info("S'ignora %s: extensió no admesa", ruta)
            continue
        coincidencia = _PREFIX.match(nom)
        if coincidencia is None:
            logging.warning("S'ignora %s: el nom no comença amb un número", ruta)
            continue
        numero = int(coincidencia.group(1))
        if not 1 <= numero <= 255:
            logging.warning("S'ignora %s: el número %d és fora de 1..255", ruta, numero)
            continue
        if numero in resultat:
            logging.warning("Número %d repetit: faig servir %s i ignoro %s",
                            numero, os.path.basename(resultat[numero]), nom)
            continue
        resultat[numero] = ruta
    return resultat


def llista_visuals(carpeta_general):
    """Llista dels visuals (vídeos i fotos) de `carpeta_general/visual`."""
    carpeta = os.path.join(carpeta_general, "visual")
    visuals = llista_numerada(carpeta, EXTENSIONS_VISUAL)
    logging.info("Visuals a %s: %d fitxers", carpeta, len(visuals))
    for numero in sorted(visuals):
        logging.info("  visual %d: %s", numero, os.path.basename(visuals[numero]))
    return visuals
