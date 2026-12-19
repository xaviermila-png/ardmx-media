import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest

ARREL = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, os.path.join(ARREL, "src"))

from ardmx_media.canals import EstatCanals
from ardmx_media.dmx import LectorDMX
from ardmx_media.main import publicar_estat


def carrega_monitor():
    ruta = os.path.join(ARREL, "tools", "ardmx-media-monitor")
    carregador = importlib.machinery.SourceFileLoader("ardmx_media_monitor", ruta)
    spec = importlib.util.spec_from_loader("ardmx_media_monitor", carregador)
    modul = importlib.util.module_from_spec(spec)
    carregador.exec_module(modul)
    return modul


class ProvesMonitor(unittest.TestCase):
    def estat(self, t, trames):
        canals = EstatCanals()
        for _ in range(3):
            canals.alimenta([2, 130, 255, 51, 100, 0, 0, 80, 0, 5, 30, 70])
        lector = LectorDMX()
        totals = lector.totals()
        totals["trames"] = trames
        totals["breaks"] = trames
        return {"t": t, "adreca": 451, "rebut_dmx": True, "edat_trama": 0.02,
                "crus": canals.crus, "valors": canals.resum(), "totals": totals,
                "ultim_start": 0, "pantalla": "02_video.mp4"}

    def test_publica_i_llegeix(self):
        monitor = carrega_monitor()
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, "estat.json")
            publicar_estat(self.estat(time.time(), 10), ruta)
            self.assertEqual(monitor.llegir_estat(ruta)["adreca"], 451)
            self.assertEqual(os.listdir(carpeta), ["estat.json"])

    def test_pinta_els_dotze_canals_i_la_taxa(self):
        monitor = carrega_monitor()
        ara = time.time()
        historial = []
        monitor.pinta(self.estat(ara - 1, 100), historial)
        text = "\n".join(monitor.pinta(self.estat(ara, 140), historial))
        self.assertIn("trames/s  40.0", text)
        self.assertIn("canals 451–462", text)
        self.assertIn("pausa", text)          # mode d'imatge 130
        self.assertIn("2.0 s", text)          # fos 51
        self.assertEqual(sum(1 for l in text.splitlines() if l.strip().startswith("+")), 12)

    def test_sense_estat(self):
        monitor = carrega_monitor()
        self.assertIn("No trobo", monitor.pinta(None, [])[0])


if __name__ == "__main__":
    unittest.main()
