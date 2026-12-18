import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

import serial

from ardmx_media.main import lectura_segura, estat_sense_dmx, pantalla_desitjada


class PortSimulat:
    def __init__(self):
        self.tancat = False

    def read(self, mida):
        raise serial.SerialException("device reports readiness to read but returned no data")

    def close(self):
        self.tancat = True


class ProvesLecturaSegura(unittest.TestCase):
    def test_serialexception_reobre_port(self):
        antic = PortSimulat()
        nou = object()

        def obrir_nou():
            return nou

        original_sleep = __import__("time").sleep
        try:
            __import__("time").sleep = lambda segons: None
            port, dades = lectura_segura(antic, obrir_nou)
        finally:
            __import__("time").sleep = original_sleep

        self.assertTrue(antic.tancat)
        self.assertIs(port, nou)
        self.assertEqual(dades, b"")

    def test_carta_a_larrencada(self):
        self.assertEqual(estat_sense_dmx(None, 100, 5, False), "carta")

    def test_carta_despres_del_timeout(self):
        self.assertEqual(estat_sense_dmx(100, 105, 5, True), "carta")

    def test_negre_amb_dmx(self):
        # Amb DMX recent la pantalla és negra, sigui quin sigui el visual.
        self.assertEqual(estat_sense_dmx(100, 102, 5, True), "negre")

    def test_sense_carta_configurada(self):
        self.assertEqual(estat_sense_dmx(100, 200, 0, True), "negre")


class ProvesPantallaDesitjada(unittest.TestCase):
    VISUALS = {1: "/srv/ardmx-media/visual/01_video.mp4", 3: "/srv/ardmx-media/visual/03_foto.jpg"}

    def test_sense_dmx_carta(self):
        self.assertEqual(pantalla_desitjada("carta", 1, self.VISUALS), ("carta", None))

    def test_visual_zero_negre(self):
        self.assertEqual(pantalla_desitjada("negre", 0, self.VISUALS), ("negre", None))

    def test_sense_valor_estable_negre(self):
        self.assertEqual(pantalla_desitjada("negre", None, self.VISUALS), ("negre", None))

    def test_visual_inexistent_negre(self):
        self.assertEqual(pantalla_desitjada("negre", 2, self.VISUALS), ("negre", None))

    def test_visual_amb_fitxer(self):
        self.assertEqual(pantalla_desitjada("negre", 3, self.VISUALS), ("fitxer", self.VISUALS[3]))


if __name__ == "__main__":
    unittest.main()
