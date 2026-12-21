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


from ardmx_media.canals import (
    EstatCanals, NOMS_CANALS, durada_fos, mode_efecte, mode_reproduccio,
)


class ProvesDescodificacio(unittest.TestCase):
    def test_modes_de_reproduccio(self):
        self.assertEqual([mode_reproduccio(v) for v in (0, 63, 64, 127, 128, 191, 192, 255)],
                         ["bucle", "bucle", "un_cop", "un_cop", "pausa", "pausa", "stop", "stop"])

    def test_mode_efecte(self):
        self.assertEqual([mode_efecte(v) for v in (0, 63, 64, 127, 128, 191, 192, 255)],
                         ["un_cop", "un_cop", "un_cop", "un_cop", "bucle", "bucle", "bucle", "bucle"])

    def test_durada_fos(self):
        self.assertEqual(durada_fos(0), 0)
        self.assertEqual(durada_fos(255), 10.0)
        self.assertEqual(durada_fos(51), 2.0)

    def test_dotze_noms(self):
        self.assertEqual(len(NOMS_CANALS), 12)

    def test_trama_amb_tots_els_canals_a_zero(self):
        estat = EstatCanals()
        trama = bytes(513)  # start code 0 + 512 canals a 0
        for _ in range(3):
            estat.alimenta(canals(trama, 1))
        resum = estat.resum()
        self.assertEqual(resum["visual"], 0)
        self.assertEqual(resum["mode_imatge"], "bucle")
        self.assertEqual(resum["mode_efecte"], "un_cop")
        self.assertEqual(resum["brillantor"], 0)
        self.assertEqual(resum["volum_efectes"], 0)

    def test_filtrats_esperen_tres_trames_i_immediats_no(self):
        estat = EstatCanals()
        vals = [3, 150, 200, 51, 100, 4, 70, 90, 255, 7, 30, 200]
        estat.alimenta(vals)
        self.assertIsNone(estat.visual)
        self.assertIsNone(estat.valor("mode_imatge"))
        self.assertEqual(estat.valor("brillantor"), 200)
        self.assertEqual(estat.valor("volum_so"), 90)
        estat.alimenta(vals)
        estat.alimenta(vals)
        self.assertEqual(estat.resum(), {
            "visual": 3, "mode_imatge": "pausa", "brillantor": 200, "fos_imatge": 51,
            "volum_video": 100, "audio": 4, "mode_so": "un_cop", "volum_so": 90,
            "fos_audio": 255, "efecte": 7, "volum_efectes": 30, "mode_efecte": "bucle",
        })

    def test_fader_dins_del_mateix_mode_no_es_un_canvi(self):
        estat = EstatCanals()
        vals = [1, 200] + [0] * 10
        for _ in range(3):
            estat.alimenta(vals)
        self.assertEqual(estat.valor("mode_imatge"), "stop")
        # El fader es mou de 200 a 210, sempre dins del tram de stop.
        for valor in range(201, 211):
            estat.alimenta([1, valor] + [0] * 10)
            self.assertEqual(estat.valor("mode_imatge"), "stop")
        # Una sola trama errònia a 0 (bucle) no canvia el mode.
        estat.alimenta([1, 0] + [0] * 10)
        self.assertEqual(estat.valor("mode_imatge"), "stop")

    def test_reinicia(self):
        estat = EstatCanals()
        for _ in range(3):
            estat.alimenta([5] * 12)
        estat.reinicia()
        self.assertIsNone(estat.visual)
        self.assertIsNone(estat.valor("brillantor"))
