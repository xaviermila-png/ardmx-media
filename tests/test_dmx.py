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


def trama(*valors):
    """BREAK (marcat per PARMRK) i trama; un 0xFF real arriba doblat."""
    return b"\xff\x00\x00" + bytes((0,) + valors).replace(b"\xff", b"\xff\xff")


class ProvesTramesCurtes(unittest.TestCase):
    """Una trama més curta que l'habitual (bytes perduts a la UART) es descarta."""

    def setUp(self):
        self.lector = LectorDMX()
        bona = trama(1, 0, 255, 102, 255, 1)
        # Quatre trames bones i el BREAK de la següent: no en queda cap a mitges.
        self.assertEqual(len(self.lector.alimenta(bona * 4 + b"\xff\x00\x00")), 4)
        self.assertEqual(self.lector.llargada, 7)

    def test_trama_curta_descartada(self):
        # S'han perdut 3 bytes: els valors corren de lloc.
        dades = trama(102, 255, 1) + trama(1, 0, 255, 102, 255, 1) + b"\xff\x00\x00"
        trames = self.lector.alimenta(dades)
        self.assertEqual(trames, [bytes([0, 1, 0, 255, 102, 255, 1])])
        self.assertEqual(self.lector.n_descartades, 1)

    def test_trama_mes_llarga_acceptada(self):
        trames = self.lector.alimenta(trama(1, 0, 255, 102, 255, 1, 9, 9) + b"\xff\x00\x00")
        self.assertEqual(len(trames), 1)
        self.assertEqual(self.lector.n_descartades, 0)

    def test_llargada_nova_si_es_repeteix(self):
        curta = trama(5, 6, 7)
        trames = self.lector.alimenta(curta * 4 + b"\xff\x00\x00")
        # Les dues primeres es descarten; a la tercera seguida la llargada nova ja és l'habitual.
        self.assertEqual(self.lector.n_descartades, 2)
        self.assertEqual(trames, [bytes([0, 5, 6, 7])] * 2)
        self.assertEqual(self.lector.llargada, 4)

    def test_una_curta_entre_bones_no_canvia_lhabitual(self):
        bona = trama(1, 0, 255, 102, 255, 1)
        self.lector.alimenta(trama(9) + bona + trama(9) + bona + trama(9) + bona + b"\xff\x00\x00")
        self.assertEqual(self.lector.llargada, 7)
        self.assertEqual(self.lector.n_descartades, 3)


if __name__ == "__main__":
    unittest.main()
