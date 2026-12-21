"""Còpia de continguts des d'un llapis USB a la partició de dades.

Decisions de l'usuari (21/12/2026):
- La còpia només es fa amb una ordre (`ardmx-media-ctl usb`, i a la v2 des de
  l'app). Endollar el llapis no fa res sol.
- Al llapis, els fitxers van a les carpetes `visual/`, `audio/` i `efectes/`
  de l'arrel, numerats pel prefix del nom, com a la Pi. La resta s'ignora.
- Un fitxer que és a la Pi però no al llapis es queda.
- Regla per a cada fitxer del llapis:
    · no n'hi ha cap amb aquest número a la Pi       → «nou»
    · mateix número i nom diferent                    → «substitueix» (s'esborra el vell)
    · mateix nom i mida diferent                      → «substitueix»
    · mateix nom i mateixa mida: es compara el contingut byte a byte;
      si és diferent                                  → «substitueix»
      si és idèntic                                   → «idèntic» (no es copia)
- En acabar, el servei torna a llegir les llistes sense reiniciar-se.

La còpia es fa en un fil a part i amb prioritat baixa: el bucle principal
continua llegint el DMX. Cada fitxer s'escriu primer amb un nom temporal i,
quan és sencer i desat al disc, es canvia pel definitiu: si es talla el corrent
a mitja còpia, a la Pi hi queda el fitxer vell o el nou, mai un de mig copiat.
"""

import json
import logging
import os
import shutil
import subprocess
import threading
import time

from .continguts import (EXTENSIONS_AUDIO, EXTENSIONS_EFECTES, EXTENSIONS_VISUAL,
                         classifica)

CARPETES = (("visual", EXTENSIONS_VISUAL), ("audio", EXTENSIONS_AUDIO),
            ("efectes", EXTENSIONS_EFECTES))
PUNT_MUNTATGE = "/run/ardmx-media-usb"
SUFIX_TEMPORAL = ".ardmx-tmp"
MARGE_ESPAI = 64 * 1024 * 1024   # espai lliure que es deixa sempre a /data
BLOC = 1024 * 1024
SISTEMES = ("vfat", "exfat", "ntfs", "ntfs3", "ext4", "ext3", "ext2")


class ErrorUsb(Exception):
    """No es pot fer la còpia (no hi ha llapis, no es pot muntar...)."""


# --- Comparació i còpia d'un fitxer ------------------------------------------

def mateix_contingut(ruta_a, ruta_b):
    """True si els dos fitxers són idèntics byte a byte (s'atura a la 1a diferència)."""
    with open(ruta_a, "rb") as a, open(ruta_b, "rb") as b:
        while True:
            bloc_a = a.read(BLOC)
            bloc_b = b.read(BLOC)
            if bloc_a != bloc_b:
                return False
            if not bloc_a:
                return True


def _copia_segura(origen, desti):
    """Copia `origen` a `desti` passant per un fitxer temporal de la mateixa carpeta."""
    carpeta = os.path.dirname(desti)
    temporal = os.path.join(carpeta, "." + os.path.basename(desti) + SUFIX_TEMPORAL)
    try:
        with open(origen, "rb") as entrada, open(temporal, "wb") as sortida:
            while True:
                bloc = entrada.read(BLOC)
                if not bloc:
                    break
                sortida.write(bloc)
            sortida.flush()
            os.fsync(sortida.fileno())
        if os.path.getsize(temporal) != os.path.getsize(origen):
            raise OSError(f"mida incorrecta després de copiar {os.path.basename(origen)}")
        # Mateix propietari que la carpeta (xavier): així scp el pot sobreescriure.
        info = os.stat(carpeta)
        try:
            os.chown(temporal, info.st_uid, info.st_gid)
        except (OSError, AttributeError):
            pass
        os.chmod(temporal, 0o644)
        os.replace(temporal, desti)
    except BaseException:
        try:
            os.unlink(temporal)
        except OSError:
            pass
        raise
    _sincronitza_carpeta(carpeta)


def _sincronitza_carpeta(carpeta):
    try:
        descriptor = os.open(carpeta, os.O_RDONLY)
    except (OSError, AttributeError):
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)


def neteja_temporals(carpeta):
    """Esborra fitxers temporals d'una còpia tallada (per exemple, per un tall de corrent)."""
    try:
        noms = os.listdir(carpeta)
    except OSError:
        return
    for nom in noms:
        if nom.startswith(".") and nom.endswith(SUFIX_TEMPORAL):
            try:
                os.unlink(os.path.join(carpeta, nom))
                logging.info("Esborro la còpia tallada %s", nom)
            except OSError:
                pass


def espai_lliure(carpeta):
    return shutil.disk_usage(carpeta).free


# --- Còpia d'una carpeta sencera ---------------------------------------------

def copia_continguts(arrel_usb, arrel_desti, informa=None, espai=espai_lliure):
    """Copia `arrel_usb/{visual,audio,efectes}` a `arrel_desti/...` amb la regla de dalt.

    `informa(fila)` es crida per cada fitxer amb un diccionari:
    {"carpeta", "nom", "resultat", "detall", "mida"}; resultat és «nou»,
    «substitueix», «idèntic», «ignorat» o «error». Retorna la llista de files i
    la llista de rutes de la Pi que han canviat.
    """
    files = []
    canviades = []

    def anota(carpeta, nom, resultat, detall="", mida=None):
        fila = {"carpeta": carpeta, "nom": nom, "resultat": resultat,
                "detall": detall, "mida": mida}
        files.append(fila)
        logging.info("USB %s/%s: %s%s", carpeta, nom, resultat, f" ({detall})" if detall else "")
        if informa:
            informa(fila)

    trobada = False
    for carpeta, extensions in CARPETES:
        origen = os.path.join(arrel_usb, carpeta)
        if not os.path.isdir(origen):
            continue
        trobada = True
        desti = os.path.join(arrel_desti, carpeta)
        os.makedirs(desti, exist_ok=True)
        neteja_temporals(desti)

        valids, ignorats = classifica(origen, extensions)
        for nom, motiu in ignorats:
            anota(carpeta, nom, "ignorat", motiu)

        for numero in sorted(valids):
            ruta_usb = valids[numero]
            nom = os.path.basename(ruta_usb)
            mida = os.path.getsize(ruta_usb)
            ruta_pi = os.path.join(desti, nom)
            # Fitxers de la Pi amb el mateix número i un altre nom: se substitueixen.
            actuals, _ = classifica(desti, extensions, tots=True)
            vells = [os.path.basename(r) for r in actuals.get(numero, []) if os.path.basename(r) != nom]

            if os.path.isfile(ruta_pi):
                if os.path.getsize(ruta_pi) != mida:
                    resultat, detall = "substitueix", "mida diferent"
                elif mateix_contingut(ruta_usb, ruta_pi):
                    resultat, detall = "idèntic", ""
                else:
                    resultat, detall = "substitueix", "mateixa mida, contingut diferent"
            elif vells:
                resultat, detall = "substitueix", ""
            else:
                resultat, detall = "nou", ""
            if vells:
                text_vells = ", ".join(vells)
                detall = ", ".join(filter(None, [detall, ("esborro el duplicat " if resultat == "idèntic"
                                                          else "abans: ") + text_vells]))

            if resultat == "idèntic" and not vells:
                anota(carpeta, nom, resultat, detall, mida)
                continue
            try:
                if resultat != "idèntic":
                    if espai(desti) < mida + MARGE_ESPAI:
                        anota(carpeta, nom, "error", "no hi ha prou espai a /data", mida)
                        continue
                    _copia_segura(ruta_usb, ruta_pi)
                for vell in vells:
                    os.unlink(os.path.join(desti, vell))
                if vells:
                    _sincronitza_carpeta(desti)
            except OSError as error:
                anota(carpeta, nom, "error", str(error), mida)
                continue
            canviades.append(ruta_pi)
            anota(carpeta, nom, resultat, detall, mida)

    if not trobada:
        raise ErrorUsb("el llapis no té cap carpeta visual/, audio/ ni efectes/ a l'arrel")
    return files, canviades


# --- Llapis: trobar-lo, muntar-lo i desmuntar-lo -----------------------------

def troba_llapis(executa=subprocess.run):
    """Retorna (dispositiu, sistema de fitxers, etiqueta) de la 1a partició USB llegible."""
    sortida = executa(["lsblk", "-J", "-o", "NAME,PATH,TYPE,TRAN,FSTYPE,LABEL,MOUNTPOINT"],
                      capture_output=True, text=True, check=False).stdout
    try:
        dispositius = json.loads(sortida or "{}").get("blockdevices", [])
    except ValueError:
        dispositius = []
    for disc in dispositius:
        if disc.get("type") != "disk" or disc.get("tran") != "usb":
            continue
        for part in (disc.get("children") or []) + [disc]:
            if (part.get("fstype") or "") in SISTEMES:
                return part["path"], part["fstype"], part.get("label") or ""
    raise ErrorUsb("no trobo cap llapis USB amb un sistema de fitxers llegible "
                   "(FAT32, exFAT, NTFS o ext4)")


def munta(dispositiu, sistema, punt=PUNT_MUNTATGE, executa=subprocess.run):
    os.makedirs(punt, exist_ok=True)
    tipus = "ntfs3" if sistema == "ntfs" else sistema
    resultat = executa(["mount", "-t", tipus, "-o", "ro,nosuid,nodev,noexec", dispositiu, punt],
                       capture_output=True, text=True, check=False)
    if resultat.returncode != 0:
        raise ErrorUsb(f"no puc muntar {dispositiu}: {resultat.stderr.strip()}")


def desmunta(punt=PUNT_MUNTATGE, executa=subprocess.run):
    resultat = executa(["umount", punt], capture_output=True, text=True, check=False)
    if resultat.returncode != 0:
        executa(["umount", "-l", punt], capture_output=True, text=True, check=False)
        logging.warning("El llapis s'ha desmuntat en diferit: %s", resultat.stderr.strip())


# --- Feina en segon pla, per al servei ---------------------------------------

class CopiaUsb:
    """Una còpia en un fil a part. El bucle principal en llegeix l'estat."""

    def __init__(self, arrel_desti, prioritat=19):
        self.arrel_desti = arrel_desti
        self.prioritat = prioritat
        self.en_curs = False
        self.acabada = False
        self.files = []
        self.error = None
        self.llapis = None
        self.canviades = []
        self.pendent_recarrega = False   # el bucle principal ha de rellegir les llistes
        self.inici = None
        self.final = None
        self._fil = None
        self._bloqueig = threading.Lock()

    def comenca(self):
        with self._bloqueig:
            if self.en_curs:
                return False
            self.en_curs, self.acabada = True, False
            self.files, self.error, self.llapis, self.canviades = [], None, None, []
            self.inici, self.final = time.time(), None
        self._fil = threading.Thread(target=self._treballa, name="usb", daemon=True)
        self._fil.start()
        return True

    def _treballa(self):
        try:
            # Prioritat baixa només per a aquest fil: el vídeo i el DMX passen davant.
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), self.prioritat)
        except (OSError, AttributeError):
            pass
        muntat = False
        try:
            dispositiu, sistema, etiqueta = troba_llapis()
            self.llapis = {"dispositiu": dispositiu, "sistema": sistema, "etiqueta": etiqueta}
            logging.info("USB: copio des de %s (%s, «%s»)", dispositiu, sistema, etiqueta)
            munta(dispositiu, sistema)
            muntat = True
            _, self.canviades = copia_continguts(PUNT_MUNTATGE, self.arrel_desti,
                                                 informa=self.files.append)
        except ErrorUsb as error:
            self.error = str(error)
            logging.warning("USB: %s", error)
        except Exception as error:          # que el fil no mori en silenci
            self.error = f"error inesperat: {error}"
            logging.exception("USB: error inesperat")
        finally:
            if muntat:
                desmunta()
            self.final = time.time()
            self.pendent_recarrega = True
            self.acabada, self.en_curs = True, False
            logging.info("USB: còpia acabada (%d fitxers, %d canvis)%s", len(self.files),
                         len(self.canviades), f"; error: {self.error}" if self.error else "")

    def estat(self, des_de=0):
        """Estat per a l'ordre: les files a partir de `des_de` (per anar-les mostrant)."""
        files = list(self.files)
        resum = {}
        for fila in files:
            resum[fila["resultat"]] = resum.get(fila["resultat"], 0) + 1
        return {"en_curs": self.en_curs, "acabada": self.acabada, "error": self.error,
                "llapis": self.llapis, "files": files[des_de:], "total": len(files),
                "resum": resum,
                "segons": None if self.inici is None else
                round((self.final or time.time()) - self.inici, 1)}
