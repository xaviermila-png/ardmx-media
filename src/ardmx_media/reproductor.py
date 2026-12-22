#!/usr/bin/env python3
"""Superfície de pantalla i carta d'ajust de l'ARDMX Media."""

import json
import logging
import os
import socket
import subprocess
import time

RUTA_NEGRA = "/var/lib/ardmx-media/negra.ppm"
RUTA_CARTA = "/opt/ardmx-media/carta.png"
RUTA_SOCL = "/run/ardmx-media/mpv.sock"
RUTA_BIPS = "/var/lib/ardmx-media/identifica.wav"

EXTENSIONS_FOTO = (".jpg", ".png")
# La GPU de la Zero 2W (VideoCore IV) no admet textures de més de 2048 px:
# una foto més gran es veu amb els colors trencats. Les fotos es redueixen
# per CPU (un sol cop, és una imatge fixa) a 1920x1080 com a màxim, sense
# deformar-les. L'opció és només per a aquest fitxer: no afecta els vídeos.
OPCIONS_FOTO = "vf=[lavfi=[scale=1920:1080:force_original_aspect_ratio=decrease]]"


# Si el monitor o el projector estan apagats quan arrenca l'mpv, la Pi no rep
# l'EDID i el mode «preferit» del kernel és un de petit (1024x768): la imatge
# surt amb franges i deformada fins que es reinicia. Per això es demana sempre
# 1920x1080. Sense EDID, el kernel només l'ofereix gràcies a
# `video=HDMI-A-1:1920x1080MR@60D` de cmdline.txt (CVT amb blanking reduït,
# 138,5 MHz): el 1920x1080 sense «MR» (172,8 MHz) la Zero 2W el rebutja.
MODE_DRM = "1920x1080"

# Sortida de so segons [so] sortida de config.ini. «i2s» és el DAC PCM5102A
# amb la mescla dmix de /etc/alsa/conf.d/60-ardmx-media.conf; «hdmi», només
# per a proves (sense EDID el monitor no accepta àudio).
DISPOSITIUS_SO = {
    "i2s": "alsa/ardmx_dac",
    "hdmi": "alsa/default:CARD=vc4hdmi",
}
TEMPS_VO = 15.0  # segons màxims perquè l'mpv mostri la carta (a l'arrencada triga més)
# Segons màxims perquè un mpv viu creï el sòcol IPC. Abans eren 5 s i no n'hi havia
# prou: amb poca memòria lliure (els quatre mpv ocupen la major part dels 416 MB de
# la Zero 2W) i la memòria cau buida (per exemple, després de l'apt-get d'un
# desplegament), l'mpv triga fins a 4-7 s a carregar les seves 227 biblioteques.
# Mesurat el 22/12/2026. Si l'mpv surt, es detecta de seguida igualment.
TEMPS_SOCOL = 20.0
AVIS_SOCOL = 3.0  # a partir d'aquí s'anota al registre que ha anat lent


def arguments_mpv(fitxer_inicial=RUTA_CARTA, ruta_socl=RUTA_SOCL, mode_drm=MODE_DRM,
                  sortida_so="i2s"):
    """Construeix les opcions del reproductor DRM permanent.

    El servei arrenca l'mpv amb la imatge negra: la carta només surt si no
    arriba DMX (22/12/2026).
    """
    mode = [f"--drm-mode={mode_drm}"] if mode_drm else []
    return [
        "mpv",
        *mode,
        f"--audio-device={DISPOSITIUS_SO[sortida_so]}",
        "--config=no",
        # Cap script Lua (osc, stats, console, ytdl...): no se'n fa servir cap i
        # cadascun ocupa memòria, que a la Zero 2W va justa (22/12/2026).
        "--load-scripts=no",
        # vo=gpu sobre DRM/KMS (sense compositor): la GPU escala i converteix els
        # colors. Amb --vo=drm la conversió es fa per CPU i un vídeo 1080p30
        # perd la meitat de les imatges a la Zero 2W.
        "--vo=gpu",
        "--gpu-context=drm",
        "--drm-connector=HDMI-A-1",
        "--fs",
        "--image-display-duration=inf",
        # La carta arrenca en bucle; després la capa d'imatge decideix el bucle
        # de cada vídeo (bucle o un cop) amb la propietat loop-file.
        "--loop-file=inf",
        # Mode «un cop»: en acabar, el vídeo es queda a l'última imatge.
        "--keep-open=yes",
        "--idle=yes",
        "--no-osc",
        "--osd-level=0",
        "--no-terminal",
        "--audio-display=no",
        # Descodificació per CPU: v4l2m2m-copy copia cada imatge i perd frames
        # (mesurat el 18/12/2026: 1080p30 sense pèrdues amb --hwdec=no, ~165 % CPU).
        "--hwdec=no",
        f"--input-ipc-server={ruta_socl}",
        fitxer_inicial,
    ]


def ordre_fitxer(ruta, opcions=None):
    """Ordre IPC per carregar un fitxer; les fotos amb el filtre de reducció.

    `opcions` són opcions de l'mpv només per a aquest fitxer (per exemple
    "aid=no,start=1.5"), separades per comes.
    """
    llista = []
    if os.path.splitext(ruta)[1].lower() in EXTENSIONS_FOTO:
        llista.append(OPCIONS_FOTO)
    if opcions:
        llista.append(opcions)
    if llista:
        # loadfile <fitxer> <mode> <índex> <opcions> (mpv >= 0.38)
        return ["loadfile", ruta, "replace", -1, ",".join(llista)]
    return ["loadfile", ruta, "replace"]


class ClientMpv:
    """Un procés mpv controlat per IPC (sòcol Unix, JSON)."""

    def __init__(self, ruta_socl):
        self.ruta_socl = ruta_socl
        self.proc = None
        self.connexio = None
        self._peticio = 0
        self._entrada = b""

    def _engegar_proces(self, arguments):
        self._llancar_proces(arguments)
        self._connectar()

    def _llancar_proces(self, arguments):
        """Engega el procés sense esperar-lo: així es poden engegar tots alhora."""
        if os.path.exists(self.ruta_socl):
            os.unlink(self.ruta_socl)
        self.proc = subprocess.Popen(arguments)
        self._inici_proces = time.monotonic()

    def _connectar(self):
        """Espera que l'mpv llançat creï el sòcol IPC i s'hi connecta."""
        inici = self._inici_proces
        # Només s'avisa si ha calgut esperar de debò (amb els quatre mpv llançats
        # alhora, els de so ja tenen el sòcol quan la pantalla està a punt).
        ha_esperat = not os.path.exists(self.ruta_socl)
        while time.monotonic() - inici < TEMPS_SOCOL:
            if os.path.exists(self.ruta_socl):
                break
            if self.proc.poll() is not None:
                raise RuntimeError(f"mpv ha sortit amb codi {self.proc.returncode}")
            time.sleep(0.05)

        if not os.path.exists(self.ruta_socl):
            self.proc.terminate()
            raise RuntimeError(f"mpv no ha creat el sòcol IPC en {TEMPS_SOCOL:.0f} s")
        trigat = time.monotonic() - inici
        if ha_esperat and trigat >= AVIS_SOCOL:
            logging.warning("L'mpv (%s) ha trigat %.1f s a crear el sòcol IPC",
                            os.path.basename(self.ruta_socl), trigat)

        self.connexio = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self.connexio.connect(self.ruta_socl)
        except Exception:
            self.proc.terminate()
            self.connexio.close()
            self.connexio = None
            raise
        # Els esdeveniments de mpv (un per volta de bucle, etc.) no es fan servir:
        # sense desactivar-los omplirien el sòcol perquè ningú no els llegeix.
        self._entrada = b""
        self.ordre("disable_event", "all")
        self._despres_de_connectar()

    def _despres_de_connectar(self):
        """Per a les subclasses que necessiten algun esdeveniment de l'mpv."""

    def _esdeveniment(self, nom):
        """Esdeveniment de l'mpv llegit del sòcol (només els que s'han activat)."""

    def _processa(self, dades):
        """Separa les línies rebudes; retorna les respostes i passa els esdeveniments."""
        self._entrada += dades
        respostes = []
        while b"\n" in self._entrada:
            linia, self._entrada = self._entrada.split(b"\n", 1)
            try:
                missatge = json.loads(linia)
            except ValueError:
                continue
            if "event" in missatge:
                self._esdeveniment(missatge["event"])
            else:
                respostes.append(missatge)
        return respostes

    def viu(self):
        """Indica si el procés mpv continua en marxa."""
        return self.proc is not None and self.proc.poll() is None

    def ordre(self, *args):
        if self.connexio is None:
            raise RuntimeError("mpv no està iniciat")
        self._buida()
        missatge = json.dumps({"command": list(args)}) + "\n"
        self.connexio.sendall(missatge.encode("utf-8"))

    def ordre_nom(self, nom, **arguments):
        """Ordre de l'mpv amb arguments per nom (per exemple, osd-overlay)."""
        if self.connexio is None:
            raise RuntimeError("mpv no està iniciat")
        self._buida()
        missatge = json.dumps({"command": {"name": nom, **arguments}}) + "\n"
        self.connexio.sendall(missatge.encode("utf-8"))

    def canviar_sortida_so(self, sortida_so):
        """Canvia la sortida de so en calent (i2s o hdmi), sense reiniciar l'mpv."""
        self.sortida_so = sortida_so
        self.ordre("set_property", "audio-device", DISPOSITIUS_SO[sortida_so])

    def consulta(self, propietat, temps_maxim=0.5):
        """Llegeix una propietat de l'mpv i n'espera la resposta."""
        if self.connexio is None:
            raise RuntimeError("mpv no està iniciat")
        self._buida()
        self._peticio += 1
        id_peticio = self._peticio
        missatge = json.dumps({"command": ["get_property", propietat],
                               "request_id": id_peticio}) + "\n"
        self.connexio.sendall(missatge.encode("utf-8"))
        limit = time.monotonic() + temps_maxim
        while time.monotonic() < limit:
            self.connexio.settimeout(max(limit - time.monotonic(), 0.01))
            try:
                dades = self.connexio.recv(4096)
            except socket.timeout:
                break
            finally:
                self.connexio.settimeout(None)
            if not dades:
                raise ConnectionError("mpv ha tancat el sòcol IPC")
            for resposta in self._processa(dades):
                if resposta.get("request_id") == id_peticio:
                    if resposta.get("error") != "success":
                        raise RuntimeError(f"mpv: {propietat}: {resposta.get('error')}")
                    return resposta.get("data")
        raise TimeoutError(f"mpv no respon la propietat {propietat}")

    def _buida(self):
        """Descarta les respostes pendents de mpv sense bloquejar (i en llegeix els esdeveniments)."""
        while True:
            try:
                dades = self.connexio.recv(4096, socket.MSG_DONTWAIT)
            except (BlockingIOError, InterruptedError):
                return
            if not dades:
                raise ConnectionError("mpv ha tancat el sòcol IPC")
            self._processa(dades)

    def aturar(self):
        if self.connexio is not None:
            try:
                self.connexio.close()
            except Exception:
                pass
            self.connexio = None
        if self.proc is not None:
            try:
                if self.proc.poll() is None:
                    self.proc.terminate()
                    # Espera que alliberi la pantalla DRM abans d'engegar-ne un altre.
                    self.proc.wait(timeout=3)
            except Exception:
                pass
            self.proc = None


class Pantalla(ClientMpv):
    def __init__(self, ruta_negra=RUTA_NEGRA, ruta_carta=RUTA_CARTA,
                 ruta_socl=RUTA_SOCL, sortida_so="i2s"):
        super().__init__(ruta_socl)
        self.sortida_so = sortida_so
        self.ruta_negra = ruta_negra
        self.ruta_carta = ruta_carta
        # Si el fitxer carregat ja és a la pantalla: «esperant_fitxer» després d'un
        # loadfile, «esperant_imatge» quan l'mpv l'ha obert (file-loaded) i «llesta»
        # quan en mostra la primera imatge (playback-restart).
        self.fase = "llesta"

    def _despres_de_connectar(self):
        self.ordre("enable_event", "file-loaded")
        self.ordre("enable_event", "playback-restart")

    def _esdeveniment(self, nom):
        if nom == "file-loaded" and self.fase == "esperant_fitxer":
            self.fase = "esperant_imatge"
        elif nom == "playback-restart" and self.fase == "esperant_imatge":
            self.fase = "llesta"

    def _carrega(self, *ordre):
        self.fase = "esperant_fitxer"
        self.ordre(*ordre)

    def primera_imatge(self):
        """True si l'últim fitxer carregat ja mostra la primera imatge."""
        if self.connexio is not None and self.fase != "llesta":
            self._buida()
        return self.fase == "llesta"

    def generar_negra(self):
        os.makedirs(os.path.dirname(self.ruta_negra), exist_ok=True)
        with open(self.ruta_negra, "w", encoding="ascii") as fitxer:
            fitxer.write("P3\n16 16\n255\n")
            fitxer.write(("0 0 0 " * 256).strip() + "\n")

    def llancar(self):
        """Engega l'mpv (amb la imatge negra) sense esperar-lo; `iniciar()` l'acaba."""
        self.generar_negra()
        if not os.path.isfile(self.ruta_carta):
            raise FileNotFoundError(f"No existeix la carta d'ajust: {self.ruta_carta}")
        self._llancar_proces(arguments_mpv(self.ruta_negra, self.ruta_socl, MODE_DRM,
                                           self.sortida_so))

    def iniciar(self):
        if self.proc is None:
            self.llancar()
        self._connectar()
        if self._sortida_preparada():
            return
        # La pantalla no ofereix 1920x1080: es torna a engegar amb el mode que
        # triï l'mpv, perquè la pantalla no quedi mai sense control.
        logging.warning("L'mpv no pot mostrar imatge amb el mode %s; l'engego amb el mode per defecte",
                        MODE_DRM)
        self.aturar()
        self._engegar(None)
        if not self._sortida_preparada():
            logging.error("L'mpv no mostra imatge ni amb el mode per defecte")

    def _sortida_preparada(self):
        """Espera que l'mpv tingui la sortida de vídeo configurada (mostra la carta)."""
        limit = time.monotonic() + TEMPS_VO
        while time.monotonic() < limit:
            try:
                if self.consulta("vo-configured"):
                    dimensions = self.consulta("osd-dimensions") or {}
                    logging.info("Sortida de vídeo: %sx%s", dimensions.get("w"), dimensions.get("h"))
                    return True
            except (RuntimeError, TimeoutError):
                pass
            if not self.viu():
                return False
            time.sleep(0.1)
        return False

    def _engegar(self, mode_drm):
        self._engegar_proces(arguments_mpv(self.ruta_negra, self.ruta_socl, mode_drm,
                                           self.sortida_so))

    def mostrar_negra(self):
        self._carrega("loadfile", self.ruta_negra, "replace")

    def mostrar_carta(self):
        self._carrega("loadfile", self.ruta_carta, "replace")

    def mostrar_text(self, text):
        """Text gran al mig de la pantalla, per sobre de la imatge (identifica't)."""
        self.ordre_nom("osd-overlay", id=1, format="ass-events",
                       data="{\\an5\\fs260\\bord10\\shad0\\1c&HFFFFFF&\\3c&H000000&}" + text,
                       res_x=1920, res_y=1080)

    def amagar_text(self):
        self.ordre_nom("osd-overlay", id=1, format="none", data="")

    def mostrar_fitxer(self, ruta):
        """Carrega un vídeo o una foto amb el bucle i la pausa del moment."""
        self._carrega(*ordre_fitxer(ruta))

    def carregar(self, ruta, bucle, pausa):
        """Carrega un fitxer des del principi: en bucle o un cop, i pausat o no.

        La pausa i el bucle es fixen abans del loadfile perquè el fitxer nou ja
        arrenqui així (en pausa es queda a la primera imatge).
        """
        self.posar_pausa(pausa)
        self.posar_bucle(bucle)
        self.mostrar_fitxer(ruta)

    def posar_bucle(self, bucle):
        self.ordre("set_property", "loop-file", "inf" if bucle else "no")

    def posar_pausa(self, pausa):
        self.ordre("set_property", "pause", bool(pausa))

    def ha_acabat(self):
        """True si el fitxer actual ha arribat al final (un cop, amb keep-open)."""
        return bool(self.consulta("eof-reached"))

    def posar_brillantor(self, nivell):
        """Brillantor de 0 (negre pur) a 1 (imatge original).

        Es fa amb el «contrast» de l'mpv: amb vo=gpu el multiplica la GPU en el
        mateix pas en què dibuixa la imatge, i a -100 és negre pur. Mesurat a la
        Pi el 19/12/2026 amb el vídeo 1080p: 224 % de CPU sense canvis i 229 %
        durant una rampa de 25 canvis/s; l'usuari va veure la rampa suau i el
        negre pur. (Una capa negra amb alfa per sobre no arribava al negre.)
        """
        nivell = min(max(nivell, 0.0), 1.0)
        self.ordre("set_property", "contrast", round(-100 * (1 - nivell), 2))

    def posar_volum(self, nivell):
        """Volum del vídeo de 0 (silenci) a 1 (màxim). L'mpv hi aplica una corba cúbica."""
        nivell = min(max(nivell, 0.0), 1.0)
        self.ordre("set_property", "volume", round(100 * nivell, 1))

    def reiniciar_en_bucle(self):
        """Torna a començar el fitxer actual des del principi, en bucle."""
        self.posar_bucle(True)
        self.ordre("seek", 0, "absolute")
        self.posar_pausa(False)

    def carregar_efecte(self, ruta, bucle, inici=0.0):
        """Mostra la imatge d'un efecte .mp4 (amb el Visual a 0), sense el seu so.

        El so de l'efecte el reprodueix el reproductor d'efectes; aquí només es
        dibuixa la imatge, des de `inici` segons perquè vagi amb el so.
        """
        self.posar_pausa(False)
        self.posar_bucle(bucle)
        opcions = "aid=no" + (f",start={inici:.2f}" if inici > 0.05 else "")
        self._carrega(*ordre_fitxer(ruta, opcions))


def arguments_audio(ruta_socl, sortida_so="i2s", keep_open=True):
    """Opcions d'un mpv només de so (música o efectes), sense pantalla."""
    return [
        "mpv",
        "--config=no",
        "--load-scripts=no",
        f"--audio-device={DISPOSITIUS_SO[sortida_so]}",
        # Només so: d'un efecte .mp4 no es descodifica la imatge.
        "--no-video",
        "--idle=yes",
        # Música en mode un cop: en acabar es queda al final (com el vídeo).
        # Efectes: en acabar, l'mpv queda inactiu (idle-active).
        f"--keep-open={'yes' if keep_open else 'no'}",
        "--no-terminal",
        "--volume=0",
        f"--input-ipc-server={ruta_socl}",
    ]


class ReproductorAudio(ClientMpv):
    """Un mpv només de so per a la capa de so o per als efectes.

    Té els mateixos mètodes que la pantalla que fa servir `imatge.CapaImatge`
    (mostrar_negra = silenci), perquè la capa de so reutilitzi les regles dels
    modes de la capa d'imatge.
    """

    def __init__(self, ruta_socl, sortida_so="i2s", keep_open=True, nom="so"):
        super().__init__(ruta_socl)
        self.sortida_so = sortida_so
        self.keep_open = keep_open
        self.nom = nom

    def llancar(self):
        """Engega l'mpv sense esperar-lo; `iniciar()` l'acaba."""
        self._llancar_proces(arguments_audio(self.ruta_socl, self.sortida_so, self.keep_open))

    def iniciar(self):
        if self.proc is None:
            self.llancar()
        self._connectar()

    def silenci(self):
        """Atura el fitxer actual (l'mpv queda inactiu, sense so)."""
        self.ordre("stop")

    # Interfície de pantalla per a CapaImatge: el negre i la carta són silenci.
    mostrar_negra = silenci
    mostrar_carta = silenci

    def carregar(self, ruta, bucle, pausa, inici=0.0):
        self.posar_pausa(pausa)
        self.posar_bucle(bucle)
        opcions = f"start={inici:.2f}" if inici > 0.05 else None
        self.ordre(*ordre_fitxer(ruta, opcions))

    def posar_bucle(self, bucle):
        self.ordre("set_property", "loop-file", "inf" if bucle else "no")

    def posar_pausa(self, pausa):
        self.ordre("set_property", "pause", bool(pausa))

    def ha_acabat(self):
        return bool(self.consulta("eof-reached"))

    def inactiu(self):
        """True si no reprodueix res (efecte acabat o aturat)."""
        return bool(self.consulta("idle-active"))

    def posicio(self):
        """Segons des del principi del fitxer actual (0 si no n'hi ha)."""
        try:
            return float(self.consulta("time-pos") or 0.0)
        except (RuntimeError, TypeError, ValueError):
            return 0.0

    def reiniciar_en_bucle(self):
        self.posar_bucle(True)
        self.ordre("seek", 0, "absolute")
        self.posar_pausa(False)

    def posar_volum(self, nivell):
        """Volum de 0 (silenci) a 1 (màxim). L'mpv hi aplica una corba cúbica."""
        nivell = min(max(nivell, 0.0), 1.0)
        self.ordre("set_property", "volume", round(100 * nivell, 1))


def generar_bips(ruta=RUTA_BIPS, n=3, freq=1000, durada=0.15, pausa=0.2, mostres=48000):
    """Crea el WAV dels bips d'«identifica't»: tres bips curts de 1 kHz."""
    import math
    import struct
    import wave
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    trossos = []
    n_bip = int(durada * mostres)
    rampa = int(0.005 * mostres)   # 5 ms de pujada i baixada: sense espetecs
    for i in range(n_bip):
        envolupant = min(1.0, i / rampa, (n_bip - 1 - i) / rampa)
        valor = int(0.5 * 32767 * envolupant * math.sin(2 * math.pi * freq * i / mostres))
        trossos.append(struct.pack("<hh", valor, valor))
    bip = b"".join(trossos)
    silenci = b"\x00\x00\x00\x00" * int(pausa * mostres)
    with wave.open(ruta, "wb") as fitxer:
        fitxer.setnchannels(2)
        fitxer.setsampwidth(2)
        fitxer.setframerate(mostres)
        fitxer.writeframes((bip + silenci) * (n - 1) + bip)
    return ruta
