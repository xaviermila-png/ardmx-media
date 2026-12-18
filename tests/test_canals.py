import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.canals import FiltreCanvis, canals


class ProvesFiltre(unittest.TestCase):
    def test_cal_tres_trames_per_canviar(self):
        filtre = FiltreCanvis()
        self.assertIsNone(filtre.alimenta(5))
        self.assertIsNone(filtre.alimenta(5))
        self.assertEqual(filtre.alimenta(5), 5)

    def test_trama_erronia_no_canvia(self):
        filtre = FiltreCanvis()
        for _ in range(3):
            filtre.alimenta(2)
        self.assertEqual(filtre.alimenta(200), 2)
        self.assertEqual(filtre.alimenta(2), 2)
        self.assertEqual(filtre.alimenta(200), 2)
        self.assertEqual(filtre.alimenta(200), 2)

    def test_valors_de_pas_no_canvien(self):
        # Una pujada de 3 a 7 passant per 4, 5 i 6 (una trama cadascun)
        filtre = FiltreCanvis()
        for _ in range(3):
            filtre.alimenta(3)
        for valor in (4, 5, 6):
            self.assertEqual(filtre.alimenta(valor), 3)
        filtre.alimenta(7)
        filtre.alimenta(7)
        self.assertEqual(filtre.alimenta(7), 7)

    def test_zero_tambe_es_filtra(self):
        filtre = FiltreCanvis()
        for _ in range(3):
            filtre.alimenta(4)
        self.assertEqual(filtre.alimenta(0), 4)
        self.assertEqual(filtre.alimenta(0), 4)
        self.assertEqual(filtre.alimenta(0), 0)

    def test_reinicia(self):
        filtre = FiltreCanvis()
        for _ in range(3):
            filtre.alimenta(9)
        filtre.reinicia()
        self.assertIsNone(filtre.valor)


class ProvesCanals(unittest.TestCase):
    def test_dotze_canals_des_de_la_base(self):
        trama = bytes([0]) + bytes(range(1, 30))
        self.assertEqual(canals(trama, 1), list(range(1, 13)))

    def test_trama_curta_omple_amb_zeros(self):
        trama = bytes([0, 10, 20])
        self.assertEqual(canals(trama, 1), [10, 20] + [0] * 10)


if __name__ == "__main__":
    unittest.main()
