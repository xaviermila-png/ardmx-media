import importlib.machinery
import importlib.util
import io
import json
import os
import socket
import sys
import tempfile
import unittest
import wave
from contextlib import redirect_stdout
from types import SimpleNamespace

ARREL = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, os.path.join(ARREL, "src"))

from ardmx_media import __version__
from ardmx_media.config import llegir_config
from ardmx_media.continguts import Durades
from ardmx_media.main import entrades_control
from ardmx_media.ordres import (DURADA_IDENTIFICA, DURADA_MAXIMA_PROVA, EstatControl, Ordres,
                                ServidorOrdres)
from ardmx_media.reproductor import generar_bips

VISUALS = {1: "/srv/ardmx-media/visual/01_movie.mp4", 3: "/srv/ardmx-media/visual/03_estrella.jpg"}
AUDIOS = {1: "/srv/ardmx-media/audio/01_to_baix.mp3"}
EFECTES = {3: "/srv/ardmx-media/efectes/03_llamp.mp4"}


class DuradesFixes:
    def durada(self, ruta):
        return {VISUALS[1]: 132.44, AUDIOS[1]: 30.04, EFECTES[3]: 2.5}.get(ruta)


class Rellotge:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def servei_de_prova(carpeta):
    ruta = os.path.join(carpeta, "config.ini")
    with open(ruta, "w", encoding="utf-8") as fitxer:
        fitxer.write("[dmx]\nadreca = 1\n[so]\nsortida = i2s\n")
    return SimpleNamespace(control=EstatControl(),
                           llistes={"visual": VISUALS, "audio": AUDIOS, "efecte": EFECTES},
                           durades=DuradesFixes(), ruta_config=ruta, rellotge=Rellotge())


class ProvesOrdres(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.servei = servei_de_prova(self.carpeta.name)
        self.ordres = Ordres(self.servei)

    def tearDown(self):
        self.carpeta.cleanup()

    def test_versio_com_v64(self):
        versio = self.ordres.versio()
        self.assertEqual(versio["tipus"], "ARDMX_MEDIA")
        self.assertEqual(versio["firmware"], __version__)
        self.assertEqual(versio["adreca"], 1)

    def test_canvi_d_adreca_es_desa_i_s_aplica(self):
        resposta = self.ordres.executa("adreca", [487])
        self.assertEqual(resposta, {"ok": True, "dades": {"adreca": 487}})
        self.assertEqual(llegir_config(self.servei.ruta_config).getint("dmx", "adreca"), 487)
        self.assertTrue(self.servei.control.recarrega_config)
        # La sortida de so no es perd en desar
        self.assertEqual(llegir_config(self.servei.ruta_config).get("so", "sortida"), "i2s")

    def test_adreca_fora_de_rang(self):
        for valor in (0, 502, "abc"):
            resposta = self.ordres.executa("adreca", [valor])
            self.assertFalse(resposta["ok"])
        self.assertEqual(llegir_config(self.servei.ruta_config).getint("dmx", "adreca"), 1)
        self.assertFalse(self.servei.control.recarrega_config)

    def test_llegir_adreca(self):
        self.assertEqual(self.ordres.executa("adreca")["dades"], {"adreca": 1})

    def test_sortida(self):
        self.assertTrue(self.ordres.executa("sortida", ["hdmi"])["ok"])
        self.assertEqual(llegir_config(self.servei.ruta_config).get("so", "sortida"), "hdmi")
        self.assertFalse(self.ordres.executa("sortida", ["usb"])["ok"])

    def test_continguts_compactes(self):
        continguts = self.ordres.continguts()
        self.assertEqual(continguts["visual"], [[1, "01_movie.mp4", "video", 132.4],
                                                [3, "03_estrella.jpg", "foto", 0]])
        self.assertEqual(continguts["audio"], [[1, "01_to_baix.mp3", "so", 30.0]])
        self.assertEqual(continguts["efecte"], [[3, "03_llamp.mp4", "video", 2.5]])
        self.assertEqual(list(self.ordres.continguts("audio")), ["audio"])
        self.assertFalse(self.ordres.executa("continguts", ["llums"])["ok"])
        # Compacte: es pot enviar en poc espai
        self.assertLess(len(json.dumps(continguts, separators=(",", ":"))), 200)

    def test_prova_i_atura(self):
        resposta = self.ordres.executa("prova", ["visual", 1])
        self.assertTrue(resposta["ok"])
        prova = self.servei.control.prova
        self.assertEqual((prova["capa"], prova["ruta"]), ("visual", VISUALS[1]))
        self.assertEqual(prova["fins"], 100.0 + DURADA_MAXIMA_PROVA)
        self.ordres.executa("atura_prova")
        self.assertIsNone(self.servei.control.prova)

    def test_prova_inexistent(self):
        self.assertFalse(self.ordres.executa("prova", ["visual", 9])["ok"])
        self.assertFalse(self.ordres.executa("prova", ["llum", 1])["ok"])
        self.assertIsNone(self.servei.control.prova)

    def test_prova_caduca_als_30_s(self):
        self.ordres.prova("audio", 1)
        self.assertFalse(self.servei.control.caduca(100.0 + DURADA_MAXIMA_PROVA - 1))
        self.assertTrue(self.servei.control.caduca(100.0 + DURADA_MAXIMA_PROVA))
        self.assertIsNone(self.servei.control.prova)

    def test_identifica_cancel_la_la_prova(self):
        self.ordres.prova("visual", 3)
        self.ordres.identifica()
        control = self.servei.control
        self.assertIsNone(control.prova)
        self.assertTrue(control.identificant)
        self.assertTrue(control.identifica_nou)
        control.caduca(100.0 + DURADA_IDENTIFICA)
        self.assertFalse(control.identificant)

    def test_ordre_desconeguda_i_arguments(self):
        self.assertFalse(self.ordres.executa("formata")["ok"])
        self.assertFalse(self.ordres.executa("prova", ["visual"])["ok"])

    def test_estat_inclou_la_prova(self):
        self.servei.control.estat = {"adreca": 1}
        self.ordres.prova("efecte", 3)
        estat = self.ordres.estat()
        self.assertEqual(estat["adreca"], 1)
        self.assertIn("03_llamp.mp4", estat["prova"])


class UsbFals:
    def __init__(self):
        self.crides = []
        self.copia = self.desa = False
        self.feina = "prova"

    def comenca(self, copia=False, desa=False):
        self.crides.append((copia, desa))
        self.copia, self.desa = copia, desa
        return True


class ProvesOrdreUsb(unittest.TestCase):
    def test_arguments(self):
        usb_fals = UsbFals()
        ordres = Ordres(SimpleNamespace(usb=usb_fals))
        for args in ([], ["copia"], ["desa"], ["desa", "copia"]):
            self.assertTrue(ordres.executa("usb", args)["ok"], args)
        self.assertEqual(usb_fals.crides, [(False, False), (True, False), (False, True), (True, True)])
        for args in (["esborra"], ["copia", "desa"], ["desa", "res"]):
            self.assertFalse(ordres.executa("usb", args)["ok"], args)
        self.assertEqual(len(usb_fals.crides), 4)


class ProvesEntradesControl(unittest.TestCase):
    IMATGE = (("fitxer", "/v/02.mp4"), "un_cop", 4.0)
    SO = (("fitxer", "/a/02.mp3"), "pausa", 2.0, 100)

    def test_sense_res_el_dmx(self):
        imatge, so, prova = entrades_control(EstatControl(), self.IMATGE, self.SO)
        self.assertEqual((imatge, so, prova), (self.IMATGE, self.SO, False))

    def test_prova_visual_nomes_la_imatge(self):
        control = EstatControl()
        control.prova = {"capa": "visual", "ruta": "/v/01.mp4", "numero": 1, "fins": 0, "id": 1}
        imatge, so, prova = entrades_control(control, self.IMATGE, self.SO)
        self.assertEqual(imatge, (("fitxer", "/v/01.mp4"), "bucle", 0.0))
        self.assertEqual(so, self.SO)
        self.assertTrue(prova)

    def test_prova_audio_a_volum_sencer(self):
        control = EstatControl()
        control.prova = {"capa": "audio", "ruta": "/a/01.mp3", "numero": 1, "fins": 0, "id": 1}
        imatge, so, prova = entrades_control(control, self.IMATGE, self.SO)
        self.assertEqual(imatge, self.IMATGE)
        self.assertEqual(so, (("fitxer", "/a/01.mp3"), "bucle", 0.0, 255))
        self.assertFalse(prova)

    def test_identifica_carta_i_silenci(self):
        control = EstatControl()
        control.identifica_fins = 10
        imatge, so, _ = entrades_control(control, self.IMATGE, self.SO)
        self.assertEqual(imatge[0], ("carta", None))
        self.assertEqual(so[0], ("carta", None))


class ProvesBipsIDurades(unittest.TestCase):
    def test_bips(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = generar_bips(os.path.join(carpeta, "bips.wav"))
            with wave.open(ruta) as fitxer:
                self.assertEqual(fitxer.getnchannels(), 2)
                durada = fitxer.getnframes() / fitxer.getframerate()
            self.assertAlmostEqual(durada, 3 * 0.15 + 2 * 0.2, places=2)

    def test_durades_en_segon_pla(self):
        durades = Durades(["/a/01.mp3", "/v/03.jpg"], mesura=lambda ruta: 12.5)
        durades.espera(2)
        self.assertEqual(durades.durada("/a/01.mp3"), 12.5)
        self.assertIsNone(durades.durada("/v/03.jpg"))


@unittest.skipUnless(hasattr(socket, "AF_UNIX") and os.name != "nt", "cal un sòcol Unix")
class ProvesServidor(unittest.TestCase):
    def test_ordre_pel_socol(self):
        with tempfile.TemporaryDirectory() as carpeta:
            servei = servei_de_prova(carpeta)
            ruta = os.path.join(carpeta, "ordres.sock")
            servidor = ServidorOrdres(ruta, Ordres(servei), grup="inexistent")
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.connect(ruta)
            client.sendall(b'{"ordre": "versio"}\n{no json}\n')
            for _ in range(20):
                servidor.atén()
            respostes = client.recv(65536).decode().strip().split("\n")
            self.assertEqual(json.loads(respostes[0])["dades"]["tipus"], "ARDMX_MEDIA")
            self.assertFalse(json.loads(respostes[1])["ok"])
            client.close()
            servidor.tanca()


class ProvesCtl(unittest.TestCase):
    def carrega(self):
        ruta = os.path.join(ARREL, "tools", "ardmx-media-ctl")
        carregador = importlib.machinery.SourceFileLoader("ardmx_media_ctl", ruta)
        spec = importlib.util.spec_from_loader("ardmx_media_ctl", carregador)
        modul = importlib.util.module_from_spec(spec)
        carregador.exec_module(modul)
        return modul

    def test_sinonims_i_ordres(self):
        ctl = self.carrega()
        enviades = []
        ctl.envia = lambda ordre, args: (enviades.append((ordre, args)) or
                                         {"ok": True, "dades": {"visual": [[1, "01.mp4", "video", 75.0]]}})
        sortida = io.StringIO()
        with redirect_stdout(sortida):
            self.assertEqual(ctl.main(["visuals"]), 0)
            self.assertEqual(ctl.main(["adreca", "487"]), 0)
            self.assertEqual(ctl.main(["atura"]), 0)
            self.assertEqual(ctl.main(["prova", "visual", "1"]), 0)
        self.assertEqual(enviades, [("continguts", ["visual"]), ("adreca", ["487"]),
                                    ("atura_prova", []), ("prova", ["visual", "1"])])
        self.assertIn("1:15", sortida.getvalue())

    def test_error_del_servei(self):
        ctl = self.carrega()
        ctl.envia = lambda ordre, args: {"ok": False, "error": "no hi ha cap visual amb el número 9"}
        with redirect_stdout(io.StringIO()):
            self.assertEqual(ctl.main(["prova", "visual", "9"]), 1)


if __name__ == "__main__":
    unittest.main()
