"""Llistes de continguts numerats pel prefix del nom del fitxer."""

import logging
import os
import re

EXTENSIONS_VISUAL = {".mp4": "video", ".jpg": "foto", ".png": "foto"}
EXTENSIONS_AUDIO = {".mp3", ".wav"}
EXTENSIONS_EFECTES = {".mp3", ".wav", ".mp4"}

_PREFIX = re.compile(r"^(\d+)")


def classifica(carpeta, extensions, tots=False):
    """Classifica els fitxers de `carpeta` pel número del principi del nom.

    Retorna (vàlids, ignorats):
    - vàlids: {número: ruta}; si dos fitxers tenen el mateix número, el primer
      per ordre alfabètic (amb `tots=True`, {número: [rutes]} amb tots).
    - ignorats: [(nom, motiu)] dels fitxers que no es fan servir.
    Els fitxers ocults (que comencen per un punt) i les subcarpetes no hi surten.
    Només compten les extensions indicades (sense distingir majúscules) i els
    números 1..255.
    """
    valids = {}
    ignorats = []
    try:
        noms = sorted(os.listdir(carpeta))
    except OSError as error:
        logging.warning("No puc llegir la carpeta %s: %s", carpeta, error)
        return valids, ignorats

    for nom in noms:
        ruta = os.path.join(carpeta, nom)
        if nom.startswith(".") or not os.path.isfile(ruta):
            continue
        if os.path.splitext(nom)[1].lower() not in extensions:
            ignorats.append((nom, "extensió no admesa"))
            continue
        coincidencia = _PREFIX.match(nom)
        if coincidencia is None:
            ignorats.append((nom, "el nom no comença amb un número"))
            continue
        numero = int(coincidencia.group(1))
        if not 1 <= numero <= 255:
            ignorats.append((nom, f"el número {numero} és fora de 1..255"))
            continue
        if tots:
            valids.setdefault(numero, []).append(ruta)
        elif numero in valids:
            ignorats.append((nom, f"número {numero} repetit (es fa servir "
                                  f"{os.path.basename(valids[numero])})"))
        else:
            valids[numero] = ruta
    return valids, ignorats


def llista_numerada(carpeta, extensions):
    """Retorna {número: ruta} dels fitxers de `carpeta` amb número al principi.

    Els fitxers que no es fan servir s'anoten al registre (vegeu `classifica`).
    """
    valids, ignorats = classifica(carpeta, extensions)
    for nom, motiu in ignorats:
        nivell = logging.INFO if motiu == "extensió no admesa" else logging.WARNING
        logging.log(nivell, "S'ignora %s: %s", os.path.join(carpeta, nom), motiu)
    return valids


def _llista(carpeta_general, subcarpeta, extensions, nom):
    carpeta = os.path.join(carpeta_general, subcarpeta)
    llista = llista_numerada(carpeta, extensions)
    logging.info("%ss a %s: %d fitxers", nom.capitalize(), carpeta, len(llista))
    for numero in sorted(llista):
        logging.info("  %s %d: %s", nom, numero, os.path.basename(llista[numero]))
    return llista


def llista_visuals(carpeta_general):
    """Llista dels visuals (vídeos i fotos) de `carpeta_general/visual`."""
    return _llista(carpeta_general, "visual", EXTENSIONS_VISUAL, "visual")


def llista_audios(carpeta_general):
    """Llista de la música i els sons de fons de `carpeta_general/audio`."""
    return _llista(carpeta_general, "audio", EXTENSIONS_AUDIO, "àudio")


def llista_efectes(carpeta_general):
    """Llista dels efectes de `carpeta_general/efectes`."""
    return _llista(carpeta_general, "efectes", EXTENSIONS_EFECTES, "efecte")


class Durades:
    """Durada dels fitxers (segons), mesurada amb ffprobe en un fil a part.

    Mesurar un fitxer triga una mica a la Zero 2W: si es fes en el bucle
    principal, el DMX quedaria aturat. Les durades es calculen en segon pla en
    arrencar i `durada()` retorna None mentre no se sap.
    """

    def __init__(self, rutes=(), mesura=None):
        import threading
        self._durades = {}
        self._mesura = mesura or durada_ffprobe
        self._fil = threading.Thread(target=self._mesura_totes, args=(list(rutes),),
                                     name="durades", daemon=True)
        self._fil.start()

    def _mesura_totes(self, rutes):
        for ruta in rutes:
            if os.path.splitext(ruta)[1].lower() in (".jpg", ".png"):
                continue
            self._durades[ruta] = self._mesura(ruta)

    def afegeix(self, rutes):
        """Mesura (o torna a mesurar) aquests fitxers en un fil nou."""
        import threading
        fil = threading.Thread(target=self._mesura_totes, args=(list(rutes),),
                               name="durades", daemon=True)
        fil.start()
        return fil

    def durada(self, ruta):
        return self._durades.get(ruta)

    def espera(self, temps=None):
        self._fil.join(temps)


def durada_ffprobe(ruta):
    import subprocess
    try:
        sortida = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", ruta],
            capture_output=True, text=True, timeout=20, check=False).stdout.strip()
        return float(sortida)
    except (OSError, ValueError, subprocess.SubprocessError):
        logging.warning("No puc mesurar la durada de %s", ruta)
        return None
