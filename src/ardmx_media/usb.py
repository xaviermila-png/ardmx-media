"""Còpia de continguts entre un llapis USB i la partició de dades, en mirall.

Decisions de l'usuari (21/12/2026):
- Només amb una ordre (`ardmx-media-ctl`, i a la v2 des de l'app). Endollar el
  llapis no fa res sol.
- Al llapis, tot va dins la carpeta `ardmx-media/` de l'arrel, amb
  `visual/`, `audio/` i `efectes/` a dins. La resta del llapis no es toca mai.
- **Càrrega** (llapis → Pi): `usb` mostra el pla, `usb copia` el fa.
  · Si no hi ha `ardmx-media/`, no es fa res i es diu. Si les carpetes són a
    l'arrel i no dins `ardmx-media/`, el pla ho avisa i no es copia.
  · Mirall per carpeta: cada carpeta que és a `ardmx-media/` queda a la Pi
    exactament igual; els fitxers de la Pi que no hi són s'esborren. Una
    carpeta que no és al llapis, a la Pi no es toca.
  · Comparació de cada fitxer del llapis:
      no n'hi ha cap amb aquest número a la Pi     → «nou»
      mateix número i nom diferent                  → «substitueix» (el vell, «esborra»)
      mateix nom i mida diferent                    → «substitueix»
      mateix nom i mateixa mida: byte a byte; diferent → «substitueix»,
                                              igual   → «idèntic»
- **Còpia de seguretat** (Pi → llapis): `usb desa` mostra el pla, `usb desa
  copia` el fa. Mirall a la inversa de les tres carpetes dins `ardmx-media/`
  (que es creen si no hi són): al llapis hi queda exactament el que té la Pi.
  Sense carpetes amb data i sense configuració. El llapis només es munta amb
  escriptura durant la còpia. Abans es comprova que hi hagi espai, i s'avisa
  si un fitxer passa de 4 GB en un llapis FAT32 (no s'hi pot desar).
- En totes dues direccions: primer es copia el que és nou o ha canviat, i
  només si totes les còpies han anat bé (i el llapis encara respon) s'esborra
  el que sobra. Si es treu el llapis o hi ha un error, no s'esborra res.
- Després d'una càrrega, el servei torna a llegir les llistes sense reiniciar-se.

La feina es fa en un fil a part i amb prioritat baixa: el bucle principal
continua llegint el DMX. Cada fitxer s'escriu primer amb un nom temporal i,
quan és sencer i desat al disc, es canvia pel definitiu: si es talla el corrent
a mitja còpia, hi queda el fitxer vell o el nou, mai un de mig copiat.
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
CARPETA_LLAPIS = "ardmx-media"
PUNT_MUNTATGE = "/run/ardmx-media-usb"
SUFIX_TEMPORAL = ".ardmx-tmp"
MARGE_PI = 64 * 1024 * 1024      # espai lliure que es deixa sempre a /data
MARGE_LLAPIS = 4 * 1024 * 1024   # al llapis, només un marge petit
LIMIT_FAT32 = 4 * 1024 ** 3 - 1  # mida màxima d'un fitxer en FAT32
BLOC = 1024 * 1024
SISTEMES = ("vfat", "exfat", "ntfs", "ntfs3", "ext4", "ext3", "ext2")
SENSE_MAJUSCULES = ("vfat", "exfat", "ntfs", "ntfs3")


class ErrorUsb(Exception):
    """No es pot fer la feina (no hi ha llapis, falta ardmx-media/...)."""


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


def _copia_segura(origen, desti, propietari=True):
    """Copia `origen` a `desti` passant per un fitxer temporal de la mateixa carpeta.

    Amb `propietari`, el fitxer queda del mateix usuari que la carpeta (a la Pi,
    xavier: així scp el pot sobreescriure). Al llapis no cal (FAT no en té).
    """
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
        if propietari:
            info = os.stat(carpeta)
            try:
                os.chown(temporal, info.st_uid, info.st_gid)
                os.chmod(temporal, 0o644)
            except (OSError, AttributeError):
                pass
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


# --- Pla genèric d'un mirall ---------------------------------------------------

def _fila(carpeta, nom, resultat, detall="", mida=None):
    return {"carpeta": carpeta, "nom": nom, "resultat": resultat, "detall": detall, "mida": mida}


def planifica(arrel_origen, arrel_desti, numerats=True, sense_majuscules=False,
              totes=False):
    """Què caldria fer perquè cada carpeta de `arrel_desti` quedi igual que la d'origen.

    Només les carpetes (visual, audio, efectes) que són a l'origen, o totes
    tres amb `totes`. Amb `numerats`, de l'origen només compten els fitxers
    numerats (com llegeix les llistes el servei) i la resta surt com a
    «ignorat»; sense, es copien tots els fitxers. Amb `sense_majuscules`, el
    destí no distingeix majúscules (FAT, exFAT, NTFS).

    Retorna les files {"carpeta", "nom", "resultat", "detall", "mida"}, amb
    resultat «ignorat», «nou», «substitueix», «idèntic» o «esborra». Retorna
    None si l'origen no té cap de les tres carpetes.
    """
    clau = (lambda nom: nom.casefold()) if sense_majuscules else (lambda nom: nom)
    files = []
    trobada = False
    for carpeta, extensions in CARPETES:
        origen = os.path.join(arrel_origen, carpeta)
        if not os.path.isdir(origen):
            continue            # carpeta que no és a l'origen: al destí no es toca
        trobada = True
        desti = os.path.join(arrel_desti, carpeta)

        if numerats:
            valids, ignorats = classifica(origen, extensions)
            for nom, motiu in ignorats:
                files.append(_fila(carpeta, nom, "ignorat", motiu))
            fonts = [valids[numero] for numero in sorted(valids)]
            actuals, _ = classifica(desti, extensions, tots=True)
        else:
            fonts = [os.path.join(origen, nom) for nom in sorted(os.listdir(origen))
                     if not nom.startswith(".") and os.path.isfile(os.path.join(origen, nom))]
            actuals = {}

        try:
            noms_desti = sorted(nom for nom in os.listdir(desti) if not nom.startswith(".")
                                and os.path.isfile(os.path.join(desti, nom)))
        except OSError:
            noms_desti = []
        per_clau = {clau(nom): nom for nom in noms_desti}

        claus_origen = set()
        for ruta_origen in fonts:
            nom = os.path.basename(ruta_origen)
            claus_origen.add(clau(nom))
            mida = os.path.getsize(ruta_origen)
            nom_desti = per_clau.get(clau(nom))
            vells = []
            if numerats:
                numero = int(classifica_numero(nom))
                vells = [os.path.basename(r) for r in actuals.get(numero, [])
                         if clau(os.path.basename(r)) != clau(nom)]
            if nom_desti is not None:
                ruta_desti = os.path.join(desti, nom_desti)
                if os.path.getsize(ruta_desti) != mida:
                    resultat, detall = "substitueix", "mida diferent"
                elif not mateix_contingut(ruta_origen, ruta_desti):
                    resultat, detall = "substitueix", "mateixa mida, contingut diferent"
                elif nom_desti != nom:
                    resultat, detall = "substitueix", f"majúscules diferents ({nom_desti})"
                else:
                    resultat, detall = "idèntic", ""
            elif vells:
                resultat, detall = "substitueix", "abans: " + ", ".join(vells)
            else:
                resultat, detall = "nou", ""
            files.append(_fila(carpeta, nom, resultat, detall, mida))

        # Sobrants: tot fitxer de la carpeta de destí que no és a l'origen.
        for nom in noms_desti:
            if clau(nom) in claus_origen:
                continue
            files.append(_fila(carpeta, nom, "esborra", "no és a l'origen",
                               os.path.getsize(os.path.join(desti, nom))))
    if totes:
        trobada = True
    return files if trobada else None


def classifica_numero(nom):
    """Número del principi del nom (el nom ja és vàlid segons `classifica`)."""
    xifres = ""
    for caracter in nom:
        if not caracter.isdigit():
            break
        xifres += caracter
    return xifres


# --- Càrrega (llapis → Pi) i còpia de seguretat (Pi → llapis) -----------------

def _te_carpetes(arrel):
    return any(os.path.isdir(os.path.join(arrel, carpeta)) for carpeta, _ in CARPETES)


def pla_carrega(arrel_llapis, arrel_pi):
    """Pla de la càrrega. Llança ErrorUsb si no s'ha de copiar res."""
    base = os.path.join(arrel_llapis, CARPETA_LLAPIS)
    if not _te_carpetes(base):
        if _te_carpetes(arrel_llapis):
            raise ErrorUsb(f"les carpetes són a l'arrel del llapis: mou-les dins "
                           f"{CARPETA_LLAPIS}/. No copio res")
        if not os.path.isdir(base):
            raise ErrorUsb(f"el llapis no té la carpeta {CARPETA_LLAPIS}/: no faig res")
        raise ErrorUsb(f"{CARPETA_LLAPIS}/ no té cap carpeta visual/, audio/ ni efectes/: "
                       f"no faig res")
    for nom in ("visual", "audio", "efectes"):
        if os.path.isdir(os.path.join(arrel_llapis, nom)):
            logging.info("USB: hi ha %s/ a l'arrel del llapis; no es fa servir", nom)
    return planifica(base, arrel_pi)


def pla_desa(arrel_pi, arrel_llapis, sistema, espai=None):
    """Pla de la còpia de seguretat. Retorna (files, problema o None).

    Un problema (no hi ha espai, un fitxer massa gran per a FAT32) impedeix
    fer la còpia: el pla el mostra i `executa_pla` no comença.
    """
    espai = espai or espai_lliure
    base = os.path.join(arrel_llapis, CARPETA_LLAPIS)
    files = planifica(arrel_pi, base, numerats=False,
                      sense_majuscules=sistema in SENSE_MAJUSCULES, totes=True)
    problemes = []
    if sistema == "vfat":
        for fila in files:
            if fila["resultat"] in ("nou", "substitueix") and fila["mida"] > LIMIT_FAT32:
                fila["resultat"] = "error"
                fila["detall"] = "passa de 4 GB: un llapis FAT32 no el pot desar"
        massa_grans = [f for f in files if f["resultat"] == "error"]
        if massa_grans:
            problemes.append(f"{len(massa_grans)} fitxer(s) de més de 4 GB: el llapis és FAT32; "
                             f"fes servir un llapis exFAT")
    # Espai: tot el que és nou, el que creix en substituir, i el temporal del més gran.
    mides_noves = {(f["carpeta"], f["nom"]): f["mida"] for f in files
                   if f["resultat"] in ("nou", "substitueix")}
    if mides_noves:
        necessari = 0
        for fila in files:
            if fila["resultat"] == "nou":
                necessari += fila["mida"]
            elif fila["resultat"] == "substitueix":
                vell = _mida_al_desti(base, fila)
                necessari += max(0, fila["mida"] - vell)
        necessari += max(mides_noves.values()) + MARGE_LLAPIS
        lliure = espai(arrel_llapis)
        if lliure < necessari:
            problemes.append(f"no hi ha prou espai al llapis: calen {_mb(necessari)}, "
                             f"n'hi ha {_mb(lliure)} lliures")
    return files, ("; ".join(problemes) or None)


def _mida_al_desti(base, fila):
    carpeta = os.path.join(base, fila["carpeta"])
    try:
        for nom in os.listdir(carpeta):
            if nom.casefold() == fila["nom"].casefold():
                return os.path.getsize(os.path.join(carpeta, nom))
    except OSError:
        pass
    return 0


def _mb(octets):
    return f"{octets / (1024 * 1024):.0f} MB"


def executa_pla(pla, arrel_origen, arrel_desti, informa=None, espai=espai_lliure,
                copia=None, marge=MARGE_PI, propietari=True):
    """Executa un pla: primer copia, i només si tot ha anat bé, esborra.

    Si una còpia falla (per exemple, s'ha tret el llapis) o l'origen o el destí
    ja no es poden llegir, no s'esborra res. `informa(fila)` es crida per cada
    fitxer fet. Retorna (files, rutes del destí que han canviat, error o None).
    """
    copia = copia or (lambda origen, desti: _copia_segura(origen, desti, propietari))
    files, canviades = [], []
    error = None

    def anota(fila):
        files.append(fila)
        logging.info("USB %s/%s: %s%s", fila["carpeta"], fila["nom"], fila["resultat"],
                     f" ({fila['detall']})" if fila["detall"] else "")
        if informa:
            informa(fila)

    carpetes = sorted({f["carpeta"] for f in pla})
    for carpeta in carpetes:
        os.makedirs(os.path.join(arrel_desti, carpeta), exist_ok=True)
        neteja_temporals(os.path.join(arrel_desti, carpeta))

    # 1. Còpies.
    for fila in pla:
        if fila["resultat"] in ("ignorat", "idèntic"):
            anota(fila)
            continue
        if fila["resultat"] == "error":
            error = fila["detall"]
            anota(fila)
            break
        if fila["resultat"] not in ("nou", "substitueix"):
            continue
        origen = os.path.join(arrel_origen, fila["carpeta"], fila["nom"])
        desti = os.path.join(arrel_desti, fila["carpeta"], fila["nom"])
        if espai(os.path.dirname(desti)) < fila["mida"] + marge:
            error = "no hi ha prou espai"
            anota(dict(fila, resultat="error", detall=error))
            break
        try:
            if "majúscules" in fila["detall"]:
                # FAT no distingeix majúscules: s'esborra el vell i es copia amb el nom bo.
                vell = fila["detall"].split("(", 1)[1].rstrip(")")
                os.unlink(os.path.join(arrel_desti, fila["carpeta"], vell))
            copia(origen, desti)
        except OSError as excepcio:
            error = f"no s'ha pogut copiar {fila['carpeta']}/{fila['nom']}: {excepcio}"
            anota(dict(fila, resultat="error", detall=str(excepcio)))
            break
        canviades.append(desti)
        anota(fila)

    # 2. Abans d'esborrar, l'origen i el destí han de continuar responent.
    if error is None:
        for arrel in (arrel_origen, arrel_desti):
            for carpeta in carpetes:
                try:
                    os.listdir(os.path.join(arrel, carpeta))
                except OSError as excepcio:
                    error = f"el llapis ja no respon: {excepcio}"
                    break
            if error:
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


def munta(dispositiu, sistema, escriptura=False, punt=PUNT_MUNTATGE, executa=subprocess.run):
    """Munta el llapis: només de lectura, si no és per desar-hi la còpia de seguretat."""
    os.makedirs(punt, exist_ok=True)
    tipus = "ntfs3" if sistema == "ntfs" else sistema
    opcions = ("rw" if escriptura else "ro") + ",nosuid,nodev,noexec"
    resultat = executa(["mount", "-t", tipus, "-o", opcions, dispositiu, punt],
                       capture_output=True, text=True, check=False)
    if resultat.returncode != 0:
        raise ErrorUsb(f"no puc muntar {dispositiu}: {resultat.stderr.strip()}")


def desmunta(punt=PUNT_MUNTATGE, executa=subprocess.run):
    executa(["sync"], capture_output=True, text=True, check=False)
    resultat = executa(["umount", punt], capture_output=True, text=True, check=False)
    if resultat.returncode != 0:
        executa(["umount", "-l", punt], capture_output=True, text=True, check=False)
        logging.warning("El llapis s'ha desmuntat en diferit: %s", resultat.stderr.strip())


# --- Feina en segon pla, per al servei ---------------------------------------

class CopiaUsb:
    """Una feina amb el llapis en un fil a part. El bucle principal en llegeix l'estat.

    `comenca(desa, copia)`: amb `desa` False és la càrrega (llapis → Pi), amb
    True la còpia de seguretat (Pi → llapis). Amb `copia` False només es fa el
    pla (què es farà, sense tocar res).
    """

    def __init__(self, arrel_pi, prioritat=19):
        self.arrel_pi = arrel_pi
        self.prioritat = prioritat
        self.en_curs = False
        self.acabada = False
        self.copia = False
        self.desa = False
        self.files = []
        self.error = None
        self.llapis = None
        self.canviades = []
        self.pendent_recarrega = False   # el bucle principal ha de rellegir les llistes
        self.inici = None
        self.final = None
        self._fil = None
        self._bloqueig = threading.Lock()

    def comenca(self, copia=False, desa=False):
        with self._bloqueig:
            if self.en_curs:
                return False
            self.en_curs, self.acabada, self.copia, self.desa = True, False, copia, desa
            self.files, self.error, self.llapis, self.canviades = [], None, None, []
            self.inici, self.final = time.time(), None
        self._fil = threading.Thread(target=self._treballa, name="usb", daemon=True)
        self._fil.start()
        return True

    @property
    def feina(self):
        return ("còpia de seguretat" if self.desa else "càrrega") + ("" if self.copia else " (pla)")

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
            logging.info("USB: %s amb %s (%s, «%s»)", self.feina, dispositiu, sistema, etiqueta)
            # Amb escriptura només durant la còpia de seguretat.
            munta(dispositiu, sistema, escriptura=self.desa and self.copia)
            muntat = True
            if self.desa:
                pla, problema = pla_desa(self.arrel_pi, PUNT_MUNTATGE, sistema)
                if not self.copia:
                    self.files.extend(pla)
                    self.error = problema
                elif problema:
                    self.files.extend(pla)
                    self.error = problema + "; no he copiat ni esborrat res"
                else:
                    for carpeta, _ in CARPETES:   # les tres, encara que siguin buides
                        os.makedirs(os.path.join(PUNT_MUNTATGE, CARPETA_LLAPIS, carpeta),
                                    exist_ok=True)
                    _, self.canviades, self.error = executa_pla(
                        pla, self.arrel_pi, os.path.join(PUNT_MUNTATGE, CARPETA_LLAPIS),
                        informa=self.files.append, marge=MARGE_LLAPIS, propietari=False)
            else:
                pla = pla_carrega(PUNT_MUNTATGE, self.arrel_pi)
                if not self.copia:
                    self.files.extend(pla)
                else:
                    _, self.canviades, self.error = executa_pla(
                        pla, os.path.join(PUNT_MUNTATGE, CARPETA_LLAPIS), self.arrel_pi,
                        informa=self.files.append)
        except ErrorUsb as error:
            self.error = str(error)
            logging.warning("USB: %s", error)
        except OSError as error:
            self.error = f"error de lectura o escriptura: {error}; no s'ha esborrat cap fitxer"
            logging.warning("USB: %s", self.error)
        except Exception as error:          # que el fil no mori en silenci
            self.error = f"error inesperat: {error}"
            logging.exception("USB: error inesperat")
        finally:
            if muntat:
                desmunta()
            self.final = time.time()
            if self.copia and not self.desa:
                self.pendent_recarrega = True
            self.acabada, self.en_curs = True, False
            logging.info("USB: %s acabada (%d fitxers, %d canvis)%s", self.feina,
                         len(self.files), len(self.canviades),
                         f"; error: {self.error}" if self.error else "")

    def estat(self, des_de=0):
        """Estat per a l'ordre: les files a partir de `des_de` (per anar-les mostrant)."""
        files = list(self.files)
        resum = {}
        for fila in files:
            resum[fila["resultat"]] = resum.get(fila["resultat"], 0) + 1
        return {"en_curs": self.en_curs, "acabada": self.acabada, "copia": self.copia,
                "desa": self.desa, "error": self.error, "llapis": self.llapis,
                "files": files[des_de:], "total": len(files), "resum": resum,
                "segons": None if self.inici is None else
                round((self.final or time.time()) - self.inici, 1)}
