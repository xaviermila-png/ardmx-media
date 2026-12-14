import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

import serial

from ardmx_media.main import lectura_segura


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


if __name__ == "__main__":
    unittest.main()
