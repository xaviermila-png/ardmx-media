import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.dmx import LectorDMX


class ProvesLectorDMX(unittest.TestCase):
    def alimenta(self, dades):
        lector = LectorDMX()
        return lector, lector.alimenta(dades)

    def test_trama_normal(self):
        lector = LectorDMX()
        dades = bytes([0xFF, 0x00, 0x00])
        dades += bytes([0x00, 10, 20, 30, 40, 50])
        dades += bytes([0xFF, 0x00, 0x00])

        trames = lector.alimenta(dades)

        self.assertEqual(len(trames), 1)
        self.assertEqual(trames[0], bytes([0x00, 10, 20, 30, 40, 50]))
        self.assertEqual(lector.n_breaks, 2)
        self.assertEqual(lector.n_trames, 1)
        self.assertEqual(lector.n_errors, 0)

    def test_tots_canals_a_zero(self):
        lector = LectorDMX()
        dades = bytes([0xFF, 0x00, 0x00])
        dades += bytes([0x00] * 6)
        dades += bytes([0xFF, 0x00, 0x00])

        trames = lector.alimenta(dades)

        self.assertEqual(len(trames), 1)
        self.assertEqual(trames[0], bytes([0x00] * 6))
        self.assertEqual(lector.n_errors, 0)

    def test_break_sense_frame(self):
        lector = LectorDMX()
        self.assertEqual(lector.alimenta(bytes([0xFF, 0x00, 0x00])), [])
        self.assertEqual(lector.n_breaks, 1)

    def test_error_de_trama_no_llista(self):
        lector = LectorDMX()
        dades = bytes([0xFF, 0x00, 0x00, 0x00])
        dades += bytes([0xFF, 0x00, 0x01])

        trames = lector.alimenta(dades)

        self.assertEqual(trames, [])
        self.assertEqual(lector.n_errors, 1)


if __name__ == "__main__":
    unittest.main()


class ProvesTotals(unittest.TestCase):
    def test_totals_no_es_perden_en_posar_a_zero(self):
        from ardmx_media.dmx import LectorDMX
        lector = LectorDMX()
        trama = b"\xff\x00\x00" + bytes(13)
        lector.alimenta(trama * 3)
        self.assertEqual(lector.totals()["trames"], 2)
        lector.reset_comptadors()
        self.assertEqual(lector.n_trames, 0)
        lector.alimenta(trama)
        self.assertEqual(lector.totals()["trames"], 3)
        self.assertEqual(lector.totals()["breaks"], 4)
