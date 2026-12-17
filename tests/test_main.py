import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

import serial

from ardmx_media.main import lectura_segura, estat_sense_dmx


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


if __name__ == "__main__":
    unittest.main()
