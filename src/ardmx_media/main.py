#!/usr/bin/env python3
"""Servei principal de l'ARDMX Media: lectura DMX, 12 canals i capes d'imatge, so i efectes."""

import json
import logging
import os
import tempfile
import time
from types import SimpleNamespace

import serial

from .canals import EstatCanals, canals, durada_fos
from .config import RUTA_CONFIG, avisa_unica, llegir_config, adreca_dmx
from .continguts import Durades, llista_audios, llista_efectes, llista_visuals
from .usb import CopiaUsb
from .dmx import LectorDMX, obrir_port
from .efectes import CapaEfectes
from .imatge import CapaImatge, FosImatge
from .ordres import EstatControl, Ordres, ServidorOrdres
from .reproductor import RUTA_BIPS, Pantalla, ReproductorAudio, generar_bips
from .so import CapaSo

RUTA_SOCL_SO_A = "/run/ardmx-media/so-a.sock"
RUTA_SOCL_SO_B = "/run/ardmx-media/so-b.sock"
RUTA_SOCL_EFECTES = "/run/ardmx-media/efectes.sock"
# Sòcol de la capa d'ordres (ardmx-media-ctl ara; el servidor BLE a la v2).
RUTA_SOCL_ORDRES = "/run/ardmx-media-ctl/ordres.sock"
VOLUM_BIPS = 0.8
# Si un mpv de so s'atura, es torna a engegar com a molt cada tants segons.
INTERVAL_REENGEGADA = 5

INTERVAL_ESTAT = 10
# La línia d'estat va al registre (a la memòria) només quan canvia el que es veu o els
# valors dels canals, o com a molt cada INTERVAL_REGISTRE segons (abans, cada 10 s:
# ~1 MB de registre per hora).
INTERVAL_REGISTRE = 300


def cal_registrar_estat(clau, clau_anterior, ara, ultim_registre, interval=INTERVAL_REGISTRE):
    """Diu si cal escriure la línia d'estat: si ha canviat la clau o ha passat l'interval."""
    return clau != clau_anterior or ultim_registre is None or ara - ultim_registre >= interval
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
# Durant un fos, la brillantor s'envia com a molt cada INTERVAL_FOS segons: amb
# voltes de ~16,5 ms, s'envia una volta sí i una no (~30 passos/s). Prou suau, i
# sense saturar l'mpv d'ordres. (Amb voltes de 22 ms i 33 ms d'interval només
# s'enviava cada 44 ms: ~20 passos/s.)
INTERVAL_FOS = 0.03
# Bytes per lectura de la UART: a 250 kbaud (amb les marques de PARMRK), 384
# bytes són ~16,5 ms, de manera que el bucle es renova unes 60 vegades per segon.
LECTURA_UART = 384


def perdudes_pantalla(pantalla):
    """Imatges perdudes per l'mpv de la pantalla en el fitxer actual (None si no respon)."""
    try:
        return int(pantalla.consulta("frame-drop-count", temps_maxim=0.2) or 0)
    except Exception:
        return None


def nom_objectiu(objectiu):
    if objectiu[0] == "fitxer":
        return os.path.basename(objectiu[1])
    return objectiu[0]


def entrades_control(control, imatge, so):
    """Aplica les proves i la identificació a les entrades de les capes.

    `imatge` = (objectiu, mode, durada_fos) i `so` = (objectiu, mode,
    durada_fos, volum), calculats a partir del DMX. Retorna les entrades que
    s'han d'aplicar i si la capa d'imatge té una prova (nivells sencers).

    - Identifica't: carta i silenci.
    - Prova d'un visual o d'un àudio: aquella capa mostra o fa sonar el fitxer
      en bucle, sense fos i a nivells sencers; l'altra continua amb el DMX.
    """
    if control.identificant:
        return (("carta", None), imatge[1], 0.0), (("carta", None), so[1], 0.0, so[3]), False
    prova_visual = control.prova_de("visual")
    if prova_visual:
        imatge = (("fitxer", prova_visual["ruta"]), "bucle", 0.0)
    prova_audio = control.prova_de("audio")
    if prova_audio:
        so = (("fitxer", prova_audio["ruta"]), "bucle", 0.0, 255)
    return imatge, so, prova_visual is not None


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
        return port_serie, port_serie.read(LECTURA_UART)
    except serial.SerialException as error:
        logging.warning("Lectura UART temporal: %s; intento reobrir el port", error)
        try:
            port_serie.close()
        except Exception:
            pass
        time.sleep(1)
        return obrir(), b""


ESPERA_ARRENCADA = 5.0  # segons sense DMX a l'arrencada abans de la carta, si carta_sense_dmx és 0


def estat_sense_dmx(ultima_trama, ara, carta_sense_dmx, ha_rebut_dmx, lector_a_punt=None):
    """Retorna què ha de mostrar la pantalla segons l'arribada de DMX.

    La carta només surt sense DMX. A l'arrencada (decisió de l'usuari,
    22/12/2026), la pantalla és negra fins que arriba la primera trama o fins
    que passen `carta_sense_dmx` segons (5 si és 0) des de `lector_a_punt`,
    l'instant en què el lector DMX comença a llegir de debò; llavors, la carta.
    Amb DMX, la carta surt després de `carta_sense_dmx` segons sense trames
    (mai, si és 0). Amb DMX sempre és negre (el contingut el decideix
    `pantalla_desitjada`).
    """
    if not ha_rebut_dmx:
        espera = carta_sense_dmx or ESPERA_ARRENCADA
        if lector_a_punt is not None and ara - lector_a_punt < espera:
            return "negre"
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


def objectiu_so(estat_dmx, audio, audios):
    """Què ha de sonar a la capa de so: ("carta", None), ("negre", None) o ("fitxer", ruta)."""
    if estat_dmx == "carta":
        return ("carta", None)
    ruta = audios.get(audio) if audio else None
    if ruta is None:
        return ("negre", None)
    return ("fitxer", ruta)


def amb_imatge_efecte(a_mostrar, factor, estat_dmx, imatge_efecte):
    """La imatge d'un efecte .mp4 només es veu si la pantalla és negra (Visual 0).

    Retorna (què es mostra, factor). Amb un visual o la carta, l'efecte no
    interromp mai la imatge.
    """
    if imatge_efecte is not None and estat_dmx != "carta" and a_mostrar[0] == "negre":
        return imatge_efecte, 1.0
    return a_mostrar, factor


def recarrega_llistes(carpeta, visuals, audios, efectes):
    """Torna a llegir les tres llistes i les actualitza sense canviar-ne l'objecte.

    Tot el servei (bucle, ordres) comparteix aquests diccionaris.
    """
    for llista, nova in ((visuals, llista_visuals(carpeta)),
                         (audios, llista_audios(carpeta)),
                         (efectes, llista_efectes(carpeta))):
        llista.clear()
        llista.update(nova)


def engegar_audio(ruta_socl, sortida, keep_open, nom):
    reproductor = ReproductorAudio(ruta_socl, sortida, keep_open=keep_open, nom=nom)
    try:
        reproductor.iniciar()
    except Exception as error:
        logging.error("No s'ha pogut engegar l'mpv de %s: %s; continuo sense", nom, error)
    return reproductor


def bucle(principal=None):
    config = llegir_config()
    base = adreca_dmx(config)
    logging.info("Inici ARDMX Media; adreça DMX=%d; sortida=%s",
                 base, config.get("so", "sortida"))

    visuals = llista_visuals(config.get("general", "carpeta"))

    carpeta = config.get("general", "carpeta")
    audios = llista_audios(carpeta)
    efectes = llista_efectes(carpeta)

    sortida = config.get("so", "sortida")
    # Els quatre mpv s'engeguen alhora i després s'esperen: carreguen les mateixes
    # biblioteques i així el DMX es comença a llegir abans (22/12/2026).
    pantalla = Pantalla(sortida_so=sortida)
    pantalla.llancar()
    reproductors_so = [ReproductorAudio(ruta, sortida, keep_open=keep_open, nom=nom)
                       for ruta, keep_open, nom in ((RUTA_SOCL_SO_A, True, "so A"),
                                                    (RUTA_SOCL_SO_B, True, "so B"),
                                                    (RUTA_SOCL_EFECTES, False, "efectes"))]
    for reproductor in reproductors_so:
        try:
            reproductor.llancar()
        except Exception as error:
            logging.error("No s'ha pogut engegar l'mpv de %s: %s", reproductor.nom, error)
    pantalla.iniciar()
    try:
        generar_bips()
    except OSError as error:
        logging.warning("No puc crear els bips d'identificació: %s", error)

    # Capa d'ordres: ardmx-media-ctl (i el BLE a la v2) hi parlen pel sòcol.
    control = EstatControl()
    servei = SimpleNamespace(
        control=control,
        llistes={"visual": visuals, "audio": audios, "efecte": efectes},
        durades=Durades(list(visuals.values()) + list(audios.values()) + list(efectes.values())),
        ruta_config=RUTA_CONFIG,
        rellotge=time.monotonic,
        usb=CopiaUsb(carpeta),
    )
    ordres = Ordres(servei)
    try:
        servidor = ServidorOrdres(RUTA_SOCL_ORDRES, ordres)
    except OSError as error:
        logging.error("No puc obrir el sòcol d'ordres %s: %s", RUTA_SOCL_ORDRES, error)
        servidor = None
    clau_control = None
    capa_prova_anterior = None
    identificacio_en_curs = False

    for reproductor in reproductors_so:
        try:
            reproductor.iniciar()
        except Exception as error:
            logging.error("No s'ha pogut engegar l'mpv de %s: %s; continuo sense",
                          reproductor.nom, error)
    so_a, so_b, rep_efectes = reproductors_so
    capa_so = CapaSo(so_a, so_b)
    capa_efectes = CapaEfectes(rep_efectes)
    ult_reengegada = 0.0

    port = obrir_port()
    lector = LectorDMX()
    estat_canals = EstatCanals()
    anterior = None
    ult_publicacio = 0.0
    ultim_estat = time.monotonic()
    ultim_registre = None
    clau_registrada = None
    errors_acumulats = 0
    descartades_acumulades = 0
    ult_config = time.monotonic()
    ultima_trama = None
    ha_rebut_dmx = False
    capa_imatge = CapaImatge(pantalla)
    fos_imatge = FosImatge()
    # Últims valors enviats a l'mpv (None = encara no s'han enviat).
    brillantor_enviada = None
    t_brillantor = 0.0
    volum_enviat = None
    # Mesura del fos d'imatge en curs (passos, espera i imatges perdudes), per al registre.
    mesura_fos = None
    error_pantalla = None
    error_so = None
    error_efectes = None
    visual_estable = None
    audio_estable = None
    efecte_estable = None

    # Des d'ara el lector DMX llegeix de debò: compta per a la carta d'arrencada.
    lector_a_punt = time.monotonic()
    logging.info("Lector DMX a punt")
    try:
        while True:
            if servidor is not None:
                servidor.atén()
            if control.recarrega_config:
                # Una ordre ha canviat la configuració: s'aplica ara mateix.
                control.recarrega_config = False
                ult_config = float("-inf")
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
                nova_sortida = config.get("so", "sortida")
                if nova_sortida != sortida:
                    sortida = nova_sortida
                    logging.info("Sortida de so canviada en calent: %s", sortida)
                    for rep in (pantalla, capa_so.veus[0].reproductor,
                                capa_so.veus[1].reproductor, capa_efectes.reproductor):
                        try:
                            rep.canviar_sortida_so(sortida)
                        except Exception as error:
                            logging.error("No puc canviar la sortida de so: %s", error)
                ult_config = ara

            port, dades = lectura_segura(port)
            if dades:
                for trama in lector.alimenta(dades):
                    ultima_trama = time.monotonic()
                    if not ha_rebut_dmx:
                        logging.info("Primera trama DMX, %.2f s després que el lector és a punt",
                                     ultima_trama - lector_a_punt)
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

            if estat_canals.valor("audio") != audio_estable:
                audio_estable = estat_canals.valor("audio")
                if audio_estable and audio_estable not in audios:
                    logging.warning("Àudio %d inexistent: silenci", audio_estable)
            if estat_canals.valor("efecte") != efecte_estable:
                efecte_estable = estat_canals.valor("efecte")
                if efecte_estable and efecte_estable not in efectes:
                    logging.warning("Efecte %d inexistent: no sona res", efecte_estable)

            if servei.usb.pendent_recarrega:
                # S'ha acabat una còpia des del llapis: es rellegeixen les llistes
                # sense reiniciar. Un fitxer substituït amb el mateix nom continua
                # fins que es torna a carregar. Si s'ha esborrat el que es veu o
                # sona, és com si el número ja no existís: negre o silenci.
                servei.usb.pendent_recarrega = False
                recarrega_llistes(carpeta, visuals, audios, efectes)
                servei.durades.afegeix([r for r in servei.usb.canviades if os.path.exists(r)])
                for nom, valor, llista in (("Visual", visual_estable, visuals),
                                           ("Àudio", audio_estable, audios),
                                           ("Efecte", efecte_estable, efectes)):
                    if valor and valor not in llista:
                        logging.warning("%s %d esborrat per la còpia del llapis: %s", nom, valor,
                                        "pantalla negra" if nom == "Visual" else "silenci")
                if capa_efectes.sonant and capa_efectes.ruta not in efectes.values() \
                        and not control.prova_de("efecte"):
                    capa_efectes.reproductor.silenci()
                    capa_efectes.ruta = None

            if not pantalla.viu():
                raise RuntimeError("mpv s'ha aturat; surto perquè systemd reiniciï el servei")

            # Un mpv de so aturat no fa caure el servei (la pantalla mana):
            # es torna a engegar, com a molt cada INTERVAL_REENGEGADA segons.
            if time.monotonic() - ult_reengegada >= INTERVAL_REENGEGADA:
                for veu_o_capa, atribut in ((capa_so.veus[0], "reproductor"),
                                            (capa_so.veus[1], "reproductor"),
                                            (capa_efectes, "reproductor")):
                    rep = getattr(veu_o_capa, atribut)
                    if not rep.viu():
                        ult_reengegada = time.monotonic()
                        logging.error("L'mpv de %s s'ha aturat; el torno a engegar", rep.nom)
                        rep.aturar()
                        nou = engegar_audio(rep.ruta_socl, sortida, rep.keep_open, rep.nom)
                        setattr(veu_o_capa, atribut, nou)
                        if atribut == "reproductor" and hasattr(veu_o_capa, "capa"):
                            veu_o_capa.capa = CapaImatge(nou)
                            veu_o_capa.capa.mostrant = ("carta", None)
                            veu_o_capa.volum_enviat = None
                        else:
                            capa_efectes.ruta = None
                            capa_efectes.volum_enviat = None

            ara = time.monotonic()
            control.caduca(ara)
            prova = control.prova
            nova_clau = (prova["id"] if prova else None, control.identificant)
            # En començar o acabar una prova o la identificació, canvi directe (sense fos).
            canvi_control = nova_clau != clau_control
            # S'acaba d'acabar (o de substituir) una prova d'efecte.
            prova_efecte_anterior = canvi_control and capa_prova_anterior == "efecte"
            clau_control = nova_clau
            capa_prova_anterior = prova["capa"] if prova else None

            carta_sense_dmx = config.getint("pantalla", "carta_sense_dmx")
            estat_dmx = estat_sense_dmx(ultima_trama, ara, carta_sense_dmx, ha_rebut_dmx,
                                        lector_a_punt)
            (objectiu, mode_imatge, durada), entrada_so, prova_visual = entrades_control(
                control,
                (pantalla_desitjada(estat_dmx, visual_estable, visuals),
                 estat_canals.valor("mode_imatge"),
                 durada_fos(estat_canals.valor("fos_imatge") or 0)),
                (objectiu_so(estat_dmx, audio_estable, audios),
                 estat_canals.valor("mode_so"),
                 durada_fos(estat_canals.valor("fos_audio") or 0),
                 estat_canals.valor("volum_so")))
            if canvi_control:
                durada = 0.0
                entrada_so = entrada_so[:2] + (0.0,) + entrada_so[3:]
            estat_fos_abans, aplicat_abans = fos_imatge.estat, fos_imatge.aplicat
            llesta = fos_imatge.estat != "esperant" or pantalla.primera_imatge()
            a_mostrar, factor = fos_imatge.actualitza(ara, objectiu, durada, llesta)
            if estat_fos_abans == "quiet" and fos_imatge.estat != "quiet":
                mesura_fos = {"t0": ara, "de": nom_objectiu(aplicat_abans), "passos": 0,
                              "perdudes": 0, "ref": perdudes_pantalla(pantalla), "t_canvi": None,
                              "espera": None}
            if mesura_fos is not None and fos_imatge.aplicat != aplicat_abans:
                # Canvi de fitxer: l'mpv torna a comptar les imatges perdudes des de 0.
                valor = perdudes_pantalla(pantalla)
                if valor is not None and mesura_fos["ref"] is not None:
                    mesura_fos["perdudes"] += max(0, valor - mesura_fos["ref"])
                mesura_fos["ref"] = 0
                mesura_fos["t_canvi"] = ara
            if mesura_fos is not None and estat_fos_abans == "esperant" \
                    and fos_imatge.estat != "esperant" and mesura_fos["t_canvi"] is not None:
                mesura_fos["espera"] = ara - mesura_fos["t_canvi"]
                if fos_imatge.espera_esgotada:
                    fos_imatge.espera_esgotada = False
                    logging.warning("La pantalla no ha avisat de la primera imatge de %s en %.1f s: "
                                    "començo el fos d'entrada igualment",
                                    nom_objectiu(fos_imatge.aplicat), mesura_fos["espera"])

            # Efectes abans que la imatge: la imatge d'un efecte .mp4 depèn de si sona.
            try:
                prova_efecte = control.prova_de("efecte")
                if control.identificant:
                    if control.identifica_nou:
                        # Comença «identifica't»: silencia l'efecte, tres bips i l'adreça.
                        control.identifica_nou = False
                        identificacio_en_curs = True
                        capa_efectes.actualitza(ara, True, None, None, None, 0)
                        capa_efectes.reproductor.posar_volum(VOLUM_BIPS)
                        capa_efectes.reproductor.carregar(RUTA_BIPS, bucle=False, pausa=False)
                        capa_efectes.volum_enviat = None
                        pantalla.mostrar_text(str(base))
                else:
                    if identificacio_en_curs:
                        identificacio_en_curs = False
                        pantalla.amagar_text()
                    if prova_efecte:
                        sonava = capa_efectes.sonant
                        capa_efectes.actualitza(ara, False, -prova_efecte["id"], prova_efecte["ruta"],
                                                "un_cop", 255)
                        if capa_efectes.sonant:
                            prova_efecte["sonat"] = True
                        elif sonava and prova_efecte.get("sonat"):
                            logging.info("Prova d'efecte acabada")
                            control.prova = None
                    else:
                        if prova_efecte_anterior:
                            # Fi d'una prova d'efecte: s'atura si encara sona, i el
                            # valor del DMX no es pren com un dispar nou.
                            if capa_efectes.sonant:
                                capa_efectes.reproductor.silenci()
                                capa_efectes.ruta = None
                            capa_efectes.ultim_valor = efecte_estable or 0
                            capa_efectes.volum_enviat = None
                        if capa_efectes.actualitza(
                                ara, estat_dmx == "carta", efecte_estable,
                                efectes.get(efecte_estable) if efecte_estable else None,
                                estat_canals.valor("mode_efecte"), estat_canals.valor("volum_efectes")):
                            logging.debug("Efecte: %s", capa_efectes.text())
                error_efectes = None
            except Exception as error:
                if str(error) != error_efectes:
                    logging.error("No s'ha pogut aplicar l'efecte: %s", error)
                    error_efectes = str(error)
            a_mostrar, factor = amb_imatge_efecte(a_mostrar, factor, estat_dmx,
                                                  capa_efectes.imatge_mp4())
            if prova_visual or (control.prova_de("efecte") and a_mostrar[0] == "efecte"):
                # Prova: brillantor i volum sencers.
                brillantor, volum = (1.0, 1.0) if a_mostrar[0] != "carta" else (1.0, 0.0)
            else:
                brillantor, volum = nivells_imatge(
                    a_mostrar, factor,
                    estat_canals.valor("brillantor"), estat_canals.valor("volum_video"))
            try:
                # La brillantor s'envia abans de carregar el fitxer nou: si el fos
                # és a 0, el fitxer no apareix de cop abans del fos d'entrada.
                extrem = brillantor != brillantor_enviada and brillantor in (0.0, 1.0)
                if brillantor_enviada is None or extrem or (
                        abs(brillantor - brillantor_enviada) >= PAS_NIVELL
                        and ara - t_brillantor >= INTERVAL_FOS):
                    pantalla.posar_brillantor(brillantor)
                    brillantor_enviada = brillantor
                    t_brillantor = ara
                    if mesura_fos is not None:
                        mesura_fos["passos"] += 1
                if volum_enviat is None or abs(volum - volum_enviat) >= PAS_NIVELL \
                        or (volum != volum_enviat and volum in (0.0, 1.0)):
                    pantalla.posar_volum(volum)
                    volum_enviat = volum
                if capa_imatge.actualitza(a_mostrar, mode_imatge,
                                          bucle_efecte=capa_efectes.bucle,
                                          inici_efecte=capa_efectes.reproductor.posicio):
                    if capa_imatge.mostrant[0] == "carta":
                        logging.info("%s: mostro la carta d'ajust",
                                     "Identifica't" if control.identificant else "Sense DMX")
                    else:
                        logging.debug("Pantalla: %s (mode %s)", capa_imatge.mostrant[1] or
                                      capa_imatge.mostrant[0], capa_imatge.mode)
                error_pantalla = None
            except Exception as error:
                # S'anota una sola vegada; es reintenta a cada volta.
                if str(error) != error_pantalla:
                    logging.error("No s'ha pogut canviar la pantalla: %s", error)
                    error_pantalla = str(error)

            if mesura_fos is not None and fos_imatge.estat == "quiet":
                valor = perdudes_pantalla(pantalla)
                if valor is not None and mesura_fos["ref"] is not None:
                    mesura_fos["perdudes"] += max(0, valor - mesura_fos["ref"])
                durada_real = ara - mesura_fos["t0"]
                espera = mesura_fos["espera"]
                logging.info("Fos d'imatge %s -> %s: %.2f s, %d passos de brillantor (%.1f/s), "
                             "espera de la primera imatge %s, imatges perdudes %d",
                             mesura_fos["de"], nom_objectiu(fos_imatge.aplicat), durada_real,
                             mesura_fos["passos"], mesura_fos["passos"] / max(durada_real, 0.01),
                             "-" if espera is None else f"{espera:.2f} s", mesura_fos["perdudes"])
                mesura_fos = None

            try:
                if capa_so.actualitza(ara, *entrada_so):
                    logging.debug("So: %s", capa_so.text())
                error_so = None
            except Exception as error:
                if str(error) != error_so:
                    logging.error("No s'ha pogut aplicar la capa de so: %s", error)
                    error_so = str(error)

            ara = time.monotonic()
            mostrant = capa_imatge.mostrant
            if mostrant[0] == "fitxer":
                text_pantalla = f"{os.path.basename(mostrant[1])} ({capa_imatge.mode})"
            elif mostrant[0] == "efecte":
                text_pantalla = f"efecte {os.path.basename(mostrant[1][0])}"
            else:
                text_pantalla = mostrant[0]
            if ara - ult_publicacio >= INTERVAL_PUBLICACIO:
                control.estat = {
                    "t": time.time(),
                    "adreca": base,
                    "rebut_dmx": ha_rebut_dmx,
                    "edat_trama": None if ultima_trama is None else round(ara - ultima_trama, 2),
                    "crus": estat_canals.crus,
                    "valors": estat_canals.resum(),
                    "totals": lector.totals(),
                    "ultim_start": lector.ultim_start,
                    "pantalla": text_pantalla,
                    "so": capa_so.text(),
                    "efecte": capa_efectes.text(),
                    "sortida": sortida,
                    "prova": ordres.estat()["prova"],
                    "identifica": control.identificant,
                }
                publicar_estat(control.estat)
                ult_publicacio = ara

            if ara - ultim_estat >= INTERVAL_ESTAT:
                dt = max(ara - ultim_estat, 0.001)
                start = "-" if lector.ultim_start is None else f"0x{lector.ultim_start:02X}"
                v = {nom: text_valor(valor) for nom, valor in estat_canals.resum().items()}
                errors_acumulats += lector.n_errors
                descartades_acumulades += lector.n_descartades
                clau = (tuple(v.items()), text_pantalla, base)
                if cal_registrar_estat(clau, clau_registrada, ara, ultim_registre):
                    logging.info(
                        "estat adreça=%d trames/s=%.1f errors=%d descartades=%d "
                        "breaks/s=%.1f bytes/s=%.0f start=%s "
                        "visual=%s mode=%s brillantor=%s volum_video=%s "
                        "audio=%s mode_so=%s volum_so=%s "
                        "efecte=%s mode_efecte=%s volum_efectes=%s pantalla=%s "
                        "so=%s sonant=%s",
                        base,
                        lector.n_trames / dt,
                        errors_acumulats,
                        descartades_acumulades,
                        lector.n_breaks / dt,
                        lector.n_bytes / dt,
                        start,
                        v["visual"], v["mode_imatge"], v["brillantor"], v["volum_video"],
                        v["audio"], v["mode_so"], v["volum_so"],
                        v["efecte"], v["mode_efecte"], v["volum_efectes"],
                        text_pantalla,
                        capa_so.text(), capa_efectes.text(),
                    )
                    clau_registrada = clau
                    ultim_registre = ara
                    errors_acumulats = 0
                    descartades_acumulades = 0
                lector.reset_comptadors()
                ultim_estat = ara
    finally:
        if servidor is not None:
            servidor.tanca()
        for rep in (pantalla, capa_so.veus[0].reproductor, capa_so.veus[1].reproductor,
                    capa_efectes.reproductor):
            try:
                rep.aturar()
            except Exception:
                pass
        port.close()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.makedirs("/srv/ardmx-media", exist_ok=True)
    bucle()


if __name__ == "__main__":
    main()
