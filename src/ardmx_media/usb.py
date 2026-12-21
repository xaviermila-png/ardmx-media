"""Còpia de continguts des d'un llapis USB a la partició de dades.

Decisions de l'usuari (21/12/2026):
- La còpia només es fa amb una ordre (`ardmx-media-ctl usb`, i a la v2 des de
  l'app). Endollar el llapis no fa res sol.
- Al llapis, els fitxers van a les carpetes `visual/`, `audio/` i `efectes/`
  de l'arrel, numerats pel prefix del nom, com a la Pi. La resta s'ignora.
- Mirall per carpeta (canvi de l'usuari, 21/12/2026): cada carpeta que és al
  llapis queda a la Pi exactament igual; els fitxers de la Pi que no hi són
  s'esborren. Una carpeta que no és al llapis, a la Pi no es toca. Si el
  llapis no té cap de les tres carpetes, no es fa res.
- Dos passos: `ardmx-media-ctl usb` mostra què es farà, sense tocar res;
  `ardmx-media-ctl usb copia` ho fa. Primer copia el que és nou o ha canviat
  i, només si totes les còpies han anat bé, esborra els sobrants.
- Regla per a cada fitxer del llapis:
    · no n'hi ha cap amb aquest número a la Pi       → «nou»
    · mateix número i nom diferent                    → «substitueix» (el vell surt com a «esborra»)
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


# --- Pla i còpia en mirall ---------------------------------------------------

def _fila(carpeta, nom, resultat, detall="", mida=None):
    return {"carpeta": carpeta, "nom": nom, "resultat": resultat, "detall": detall, "mida": mida}


def planifica(arrel_usb, arrel_desti):
    """Què caldria fer perquè la Pi quedi igual que el llapis, sense tocar res.

    Mirall per carpeta: només les carpetes (visual, audio, efectes) que són al
    llapis. Retorna una llista de files {"carpeta", "nom", "resultat",
    "detall", "mida"}, amb resultat «ignorat», «nou», «substitueix», «idèntic»
    o «esborra», en aquest ordre dins de cada carpeta.
    """
    files = []
    trobada = False
    for carpeta, extensions in CARPETES:
        origen = os.path.join(arrel_usb, carpeta)
        if not os.path.isdir(origen):
            continue            # carpeta que no és al llapis: a la Pi no es toca
        trobada = True
        desti = os.path.join(arrel_desti, carpeta)

        valids, ignorats = classifica(origen, extensions)
        for nom, motiu in ignorats:
            files.append(_fila(carpeta, nom, "ignorat", motiu))

        actuals, _ = classifica(desti, extensions, tots=True)
        noms_llapis = set()
        for numero in sorted(valids):
            ruta_usb = valids[numero]
            nom = os.path.basename(ruta_usb)
            noms_llapis.add(nom)
            mida = os.path.getsize(ruta_usb)
            ruta_pi = os.path.join(desti, nom)
            vells = [os.path.basename(r) for r in actuals.get(numero, [])
                     if os.path.basename(r) != nom]
            if os.path.isfile(ruta_pi):
                if os.path.getsize(ruta_pi) != mida:
                    resultat, detall = "substitueix", "mida diferent"
                elif mateix_contingut(ruta_usb, ruta_pi):
                    resultat, detall = "idèntic", ""
                else:
                    resultat, detall = "substitueix", "mateixa mida, contingut diferent"
            elif vells:
                resultat, detall = "substitueix", "abans: " + ", ".join(vells)
            else:
                resultat, detall = "nou", ""
            files.append(_fila(carpeta, nom, resultat, detall, mida))

        # Sobrants: tot fitxer de la carpeta de la Pi que no és al llapis.
        try:
            noms_pi = sorted(os.listdir(desti))
        except OSError:
            noms_pi = []
        for nom in noms_pi:
            ruta = os.path.join(desti, nom)
            if nom.startswith(".") or nom in noms_llapis or not os.path.isfile(ruta):
                continue
            files.append(_fila(carpeta, nom, "esborra", "no és al llapis", os.path.getsize(ruta)))

    if not trobada:
        raise ErrorUsb("el llapis no té cap carpeta visual/, audio/ ni efectes/ a l'arrel: "
                       "no faig res")
    return files


def executa_pla(arrel_usb, arrel_desti, informa=None, espai=espai_lliure, copia=None):
    """Fa la Pi igual que el llapis: primer copia, i només si tot ha anat bé, esborra.

    Si una còpia falla (per exemple, s'ha tret el llapis) o el llapis ja no es
    pot llegir, no s'esborra res. `informa(fila)` es crida per cada fitxer fet.
    Retorna (files, rutes de la Pi que han canviat, error o None).
    """
    copia = copia or _copia_segura
    pla = planifica(arrel_usb, arrel_desti)
    files, canviades = [], []
    error = None

    def anota(fila):
        files.append(fila)
        logging.info("USB %s/%s: %s%s", fila["carpeta"], fila["nom"], fila["resultat"],
                     f" ({fila['detall']})" if fila["detall"] else "")
        if informa:
            informa(fila)

    for carpeta in {f["carpeta"] for f in pla}:
        os.makedirs(os.path.join(arrel_desti, carpeta), exist_ok=True)
        neteja_temporals(os.path.join(arrel_desti, carpeta))

    # 1. Còpies.
    for fila in pla:
        if fila["resultat"] in ("ignorat", "idèntic"):
            anota(fila)
            continue
        if fila["resultat"] != "nou" and fila["resultat"] != "substitueix":
            continue
        origen = os.path.join(arrel_usb, fila["carpeta"], fila["nom"])
        desti = os.path.join(arrel_desti, fila["carpeta"], fila["nom"])
        if espai(os.path.dirname(desti)) < fila["mida"] + MARGE_ESPAI:
            error = "no hi ha prou espai a /data"
            anota(dict(fila, resultat="error", detall=error))
            break
        try:
            copia(origen, desti)
        except OSError as excepcio:
            error = f"no s'ha pogut copiar {fila['carpeta']}/{fila['nom']}: {excepcio}"
            anota(dict(fila, resultat="error", detall=str(excepcio)))
            break
        canviades.append(desti)
        anota(fila)

    # 2. Abans d'esborrar, el llapis ha de continuar llegible.
    if error is None:
        for carpeta in {f["carpeta"] for f in pla}:
            try:
                os.listdir(os.path.join(arrel_usb, carpeta))
            except OSError as excepcio:
                error = f"el llapis ja no es pot llegir: {excepcio}"
                break

    # 3. Esborrats: només si totes les còpies han anat bé.
    if error is not None:
        logging.warning("USB: %s; no s'esborra cap fitxer", error)
        return files, canviades, error + "; no s'ha esborrat cap fitxer"
    tocades = set()
    for fila in pla:
        if fila["resultat"] != "esborra":
            continue
        ruta = os.path.join(arrel_desti, fila["carpeta"], fila["nom"])
        try:
            os.unlink(ruta)
        except OSError as excepcio:
            error = f"no s'ha pogut esborrar {fila['carpeta']}/{fila['nom']}: {excepcio}"
            anota(dict(fila, resultat="error", detall=str(excepcio)))
            continue
        tocades.add(os.path.dirname(ruta))
        canviades.append(ruta)
        anota(fila)
    for carpeta in tocades:
        _sincronitza_carpeta(carpeta)
    return files, canviades, error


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
    """El pla o la còpia, en un fil a part. El bucle principal en llegeix l'estat.

    `comenca(copia=False)` només fa el pla (què es farà, sense tocar res);
    `comenca(copia=True)` el fa.
    """

    def __init__(self, arrel_desti, prioritat=19):
        self.arrel_desti = arrel_desti
        self.prioritat = prioritat
        self.en_curs = False
        self.acabada = False
        self.copia = False
        self.files = []
        self.error = None
        self.llapis = None
        self.canviades = []
        self.pendent_recarrega = False   # el bucle principal ha de rellegir les llistes
        self.inici = None
        self.final = None
        self._fil = None
        self._bloqueig = threading.Lock()

    def comenca(self, copia=False):
        with self._bloqueig:
            if self.en_curs:
                return False
            self.en_curs, self.acabada, self.copia = True, False, copia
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
            logging.info("USB: %s des de %s (%s, «%s»)", "còpia" if self.copia else "pla",
                         dispositiu, sistema, etiqueta)
            munta(dispositiu, sistema)
            muntat = True
            if self.copia:
                _, self.canviades, self.error = executa_pla(
                    PUNT_MUNTATGE, self.arrel_desti, informa=self.files.append)
            else:
                self.files.extend(planifica(PUNT_MUNTATGE, self.arrel_desti))
        except ErrorUsb as error:
            self.error = str(error)
            logging.warning("USB: %s", error)
        except OSError as error:
            self.error = f"error de lectura: {error}; no s'ha esborrat cap fitxer"
            logging.warning("USB: %s", self.error)
        except Exception as error:          # que el fil no mori en silenci
            self.error = f"error inesperat: {error}"
            logging.exception("USB: error inesperat")
        finally:
            if muntat:
                desmunta()
            self.final = time.time()
            if self.copia:
                self.pendent_recarrega = True
            self.acabada, self.en_curs = True, False
            logging.info("USB: %s acabat (%d fitxers, %d canvis)%s",
                         "còpia" if self.copia else "pla", len(self.files),
                         len(self.canviades), f"; error: {self.error}" if self.error else "")

    def estat(self, des_de=0):
        """Estat per a l'ordre: les files a partir de `des_de` (per anar-les mostrant)."""
        files = list(self.files)
        resum = {}
        for fila in files:
            resum[fila["resultat"]] = resum.get(fila["resultat"], 0) + 1
        return {"en_curs": self.en_curs, "acabada": self.acabada, "copia": self.copia,
                "error": self.error, "llapis": self.llapis, "files": files[des_de:],
                "total": len(files), "resum": resum,
                "segons": None if self.inici is None else
                round((self.final or time.time()) - self.inici, 1)}
