"""Capa d'ordres única de l'ARDMX Media (ESPECIFICACIO_v1.md, secció 8).

Tot el que es podrà fer des de l'app (per BLE, a la v2) passa per la classe
`Ordres`: llegir l'estat, canviar l'adreça i la sortida de so, llistar els
continguts, fer una prova d'un visual, d'un àudio o d'un efecte, identificar
el mòdul i llegir la versió. Les funcions no depenen de qui les crida: ara les
fa servir `ardmx-media-ctl` per un sòcol Unix (`ServidorOrdres`), i a la v2
les farà servir el servidor BLE, que només haurà de traduir els missatges
`!Vxx=valor$` / `!Vxx=?$` a aquestes funcions.

Proves i DMX conviuen (decisions de l'usuari, 21/12/2026):
- Una prova passa per davant del DMX **només a la seva capa**; les altres
  continuen obeint el DMX.
- Un visual o un àudio de prova es reprodueix en bucle fins que s'atura
  (`atura_prova`), amb un màxim de 30 s per si l'app es desconnecta. Un efecte
  de prova sona un cop (també amb el màxim de 30 s).
- Durant la prova, la brillantor i el volum són sencers.
- «Identifica't»: 10 s de carta d'ajust amb l'adreça DMX ben gran, tot el so
  en silenci excepte tres bips curts al principi. Després torna el DMX.
- «usb» diu què caldria fer perquè la Pi quedi igual que la carpeta
  ardmx-media/ del llapis USB (mirall per carpeta), sense tocar res; «usb
  copia» ho fa. «usb desa» i «usb desa copia», el mateix a la inversa (còpia
  de seguretat de la Pi al llapis). Tot en segon pla (vegeu usb.py).
  «usb_estat» en dona el progrés i el resultat de cada fitxer.
  A la v2, l'app farà servir aquests dos passos com a pantalla de confirmació.
"""

import json
import logging
import os
import socket

from . import __version__
from .config import guardar_config, llegir_config

TIPUS = "ARDMX_MEDIA"
DURADA_MAXIMA_PROVA = 30.0
DURADA_IDENTIFICA = 10.0
ADRECA_MAXIMA = 501
CAPES_PROVA = ("visual", "audio", "efecte")


class ErrorOrdre(Exception):
    """Ordre no vàlida: el missatge es retorna a qui l'ha enviada."""


class EstatControl:
    """Peticions de les ordres que el bucle principal ha d'aplicar."""

    def __init__(self):
        self.prova = None            # {"capa", "numero", "ruta", "fins", "id"}
        self.identifica_fins = None  # instant (monotònic) en què acaba
        self.identifica_nou = False  # cal començar la identificació (bips, text)
        self.recarrega_config = False
        self.estat = {}              # últim estat publicat pel bucle principal
        self._ids = 0

    def nou_id(self):
        self._ids += 1
        return self._ids

    def prova_de(self, capa):
        return self.prova if self.prova and self.prova["capa"] == capa else None

    def caduca(self, ara):
        """Acaba la prova o la identificació si han passat el temps màxim."""
        canvi = False
        if self.prova and ara >= self.prova["fins"]:
            logging.info("Prova de %s %d acabada (temps màxim)", self.prova["capa"],
                         self.prova["numero"])
            self.prova = None
            canvi = True
        if self.identifica_fins is not None and ara >= self.identifica_fins:
            logging.info("Identificació acabada: torna el DMX")
            self.identifica_fins = None
            canvi = True
        return canvi

    @property
    def identificant(self):
        return self.identifica_fins is not None


class Ordres:
    """Funcions de l'app. `servei` dona accés a la configuració i als continguts.

    `servei` ha de tenir: `control` (EstatControl), `llistes` (diccionari amb
    "visual", "audio" i "efecte" → {número: ruta}), `durades` (objecte amb
    `durada(ruta)`), `ruta_config`, `rellotge()` (temps monotònic) i `usb`
    (objecte CopiaUsb).
    """

    def __init__(self, servei):
        self.servei = servei

    @property
    def control(self):
        return self.servei.control

    # --- Lectura --------------------------------------------------------
    def versio(self):
        """Identificació de l'aparell, com la variable V64 de la família ARDMX."""
        config = llegir_config(self.servei.ruta_config)
        return {"tipus": TIPUS, "firmware": __version__,
                "adreca": config.getint("dmx", "adreca"),
                "canals": 12}

    def estat(self):
        estat = dict(self.control.estat)
        estat["prova"] = self._text_prova()
        estat["identifica"] = self.control.identificant
        return estat

    def continguts(self, capa=None):
        """Llista compacta: {capa: [[número, nom, tipus, durada_s], ...]}.

        El tipus és "video", "foto" o "so"; la durada, en segons amb un
        decimal (0 per a una foto; null si encara no s'ha pogut mesurar).
        """
        capes = [capa] if capa else list(CAPES_PROVA)
        resultat = {}
        for nom_capa in capes:
            if nom_capa not in CAPES_PROVA:
                raise ErrorOrdre(f"capa desconeguda: {nom_capa}")
            files = []
            for numero, ruta in sorted(self.servei.llistes[nom_capa].items()):
                tipus = tipus_fitxer(ruta)
                durada = 0 if tipus == "foto" else self.servei.durades.durada(ruta)
                files.append([numero, os.path.basename(ruta), tipus,
                              None if durada is None else round(durada, 1)])
            resultat[nom_capa] = files
        return resultat

    # --- Configuració ---------------------------------------------------
    def adreca(self, valor=None):
        """Llegeix o canvia l'adreça DMX (1..501). S'aplica a la trama següent."""
        config = llegir_config(self.servei.ruta_config)
        if valor is None:
            return {"adreca": config.getint("dmx", "adreca")}
        adreca = _enter(valor, "adreça")
        if not 1 <= adreca <= ADRECA_MAXIMA:
            raise ErrorOrdre(f"l'adreça ha de ser entre 1 i {ADRECA_MAXIMA}")
        config.set("dmx", "adreca", str(adreca))
        guardar_config(config, self.servei.ruta_config)
        self.control.recarrega_config = True
        logging.info("Ordre: adreça DMX → %d", adreca)
        return {"adreca": adreca}

    def sortida(self, valor=None):
        """Llegeix o canvia la sortida de so ("i2s" o "hdmi"). S'aplica en calent."""
        config = llegir_config(self.servei.ruta_config)
        if valor is None:
            return {"sortida": config.get("so", "sortida")}
        sortida = str(valor).strip().lower()
        if sortida not in ("i2s", "hdmi"):
            raise ErrorOrdre("la sortida ha de ser i2s o hdmi")
        config.set("so", "sortida", sortida)
        guardar_config(config, self.servei.ruta_config)
        self.control.recarrega_config = True
        logging.info("Ordre: sortida de so → %s", sortida)
        return {"sortida": sortida}

    # --- Proves i identificació -------------------------------------------
    def prova(self, capa, numero):
        if capa not in CAPES_PROVA:
            raise ErrorOrdre("la prova ha de ser de visual, audio o efecte")
        numero = _enter(numero, "número")
        ruta = self.servei.llistes[capa].get(numero)
        if ruta is None:
            raise ErrorOrdre(f"no hi ha cap {capa} amb el número {numero}")
        ara = self.servei.rellotge()
        self.control.identifica_fins = None
        self.control.prova = {"capa": capa, "numero": numero, "ruta": ruta,
                              "fins": ara + DURADA_MAXIMA_PROVA,
                              "id": self.control.nou_id()}
        logging.info("Ordre: prova de %s %d (%s)", capa, numero, os.path.basename(ruta))
        return {"prova": self._text_prova(), "maxim_s": DURADA_MAXIMA_PROVA}

    def atura_prova(self):
        aturada = self._text_prova()
        if self.control.prova:
            logging.info("Ordre: prova aturada")
        self.control.prova = None
        return {"aturada": aturada}

    def identifica(self):
        self.control.prova = None
        self.control.identifica_fins = self.servei.rellotge() + DURADA_IDENTIFICA
        self.control.identifica_nou = True
        logging.info("Ordre: identifica't (%d s)", DURADA_IDENTIFICA)
        return {"identifica_s": DURADA_IDENTIFICA}

    def _text_prova(self):
        prova = self.control.prova
        if not prova:
            return None
        return f"{prova['capa']} {prova['numero']} ({os.path.basename(prova['ruta'])})"

    # --- Llapis USB ---------------------------------------------------------
    def usb(self, *args):
        """Feina amb el llapis, en mirall. Sense «copia», només el pla (què es farà).

        `usb [copia]`: càrrega, del llapis a la Pi. `usb desa [copia]`: còpia
        de seguretat, de la Pi al llapis. Si ja n'hi ha una en curs, no en
        comença cap altra.
        """
        args = list(args)
        desa = bool(args) and args[0] == "desa"
        if desa:
            args.pop(0)
        if args not in ([], ["copia"]):
            raise ErrorOrdre("ús: usb [copia] | usb desa [copia]")
        copia = args == ["copia"]
        comencada = self.servei.usb.comenca(copia=copia, desa=desa)
        if comencada:
            logging.info("Ordre: %s", self.servei.usb.feina)
        return {"comencada": comencada, "en_curs": True,
                "copia": self.servei.usb.copia, "desa": self.servei.usb.desa}

    def usb_estat(self, des_de=0):
        """Progrés de la còpia: les files a partir de la número `des_de`."""
        return self.servei.usb.estat(max(0, _enter(des_de, "des_de")))

    # --- Despatx ----------------------------------------------------------
    ORDRES = ("versio", "estat", "continguts", "adreca", "sortida",
              "prova", "atura_prova", "identifica", "usb", "usb_estat")

    def executa(self, nom, args=()):
        """Executa una ordre pel nom. Retorna {"ok": True, "dades": ...} o un error."""
        if nom not in self.ORDRES:
            return {"ok": False, "error": f"ordre desconeguda: {nom}"}
        try:
            return {"ok": True, "dades": getattr(self, nom)(*args)}
        except ErrorOrdre as error:
            return {"ok": False, "error": str(error)}
        except TypeError:
            return {"ok": False, "error": f"arguments incorrectes per a {nom}"}


def tipus_fitxer(ruta):
    extensio = os.path.splitext(ruta)[1].lower()
    if extensio == ".mp4":
        return "video"
    if extensio in (".jpg", ".png"):
        return "foto"
    return "so"


def _enter(valor, nom):
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise ErrorOrdre(f"{nom} no vàlid: {valor}") from None


class ServidorOrdres:
    """Sòcol Unix sense bloqueig: una ordre JSON per línia, una resposta per línia.

    El bucle principal crida `atén()` a cada volta: no hi ha fils ni esperes,
    i una ordre mai no endarrereix la lectura del DMX més d'un instant.
    """

    def __init__(self, ruta, ordres, grup="sudo"):
        self.ruta = ruta
        self.ordres = ordres
        self.clients = {}
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        if os.path.exists(ruta):
            os.unlink(ruta)
        self.socol = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.socol.bind(ruta)
        self.socol.listen(4)
        self.socol.setblocking(False)
        # Usuaris del grup sudo (xavier) poden fer servir ardmx-media-ctl sense sudo.
        try:
            import grp
            os.chown(ruta, 0, grp.getgrnam(grup).gr_gid)
            os.chmod(ruta, 0o660)
        except (KeyError, OSError, ImportError) as error:
            logging.warning("No puc donar permisos al sòcol d'ordres %s: %s", ruta, error)

    def atén(self):
        while True:
            try:
                connexio, _ = self.socol.accept()
            except (BlockingIOError, InterruptedError):
                break
            connexio.setblocking(False)
            self.clients[connexio] = b""
        for connexio in list(self.clients):
            try:
                dades = connexio.recv(4096)
            except (BlockingIOError, InterruptedError):
                continue
            except OSError:
                dades = b""
            if not dades:
                self._tanca(connexio)
                continue
            pendent = self.clients[connexio] + dades
            while b"\n" in pendent:
                linia, pendent = pendent.split(b"\n", 1)
                self._respon(connexio, linia)
            if connexio in self.clients:
                self.clients[connexio] = pendent[-65536:]

    def _respon(self, connexio, linia):
        try:
            peticio = json.loads(linia)
            resposta = self.ordres.executa(peticio.get("ordre"), peticio.get("args") or [])
        except (ValueError, AttributeError):
            resposta = {"ok": False, "error": "petició no vàlida (cal JSON)"}
        try:
            connexio.setblocking(True)
            connexio.settimeout(1)
            connexio.sendall((json.dumps(resposta, ensure_ascii=False) + "\n").encode("utf-8"))
            connexio.setblocking(False)
        except OSError:
            self._tanca(connexio)

    def _tanca(self, connexio):
        self.clients.pop(connexio, None)
        try:
            connexio.close()
        except OSError:
            pass

    def tanca(self):
        for connexio in list(self.clients):
            self._tanca(connexio)
        try:
            self.socol.close()
            os.unlink(self.ruta)
        except OSError:
            pass
