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

    def test_arrencada_negre_fins_a_5_s_des_que_el_lector_es_a_punt(self):
        # Lector a punt als 100 s: negre fins als 105 s, i llavors la carta.
        self.assertEqual(estat_sense_dmx(None, 100.0, 5, False, 100.0), "negre")
        self.assertEqual(estat_sense_dmx(None, 104.9, 5, False, 100.0), "negre")
        self.assertEqual(estat_sense_dmx(None, 105.0, 5, False, 100.0), "carta")
        # Amb carta_sense_dmx = 0, a l'arrencada s'esperen igualment 5 s.
        self.assertEqual(estat_sense_dmx(None, 103.0, 0, False, 100.0), "negre")
        self.assertEqual(estat_sense_dmx(None, 105.0, 0, False, 100.0), "carta")

    def test_arrencada_amb_dmx_no_surt_la_carta(self):
        # Arriba DMX als 101 s: no hi ha carta, encara que el temps passi.
        self.assertEqual(estat_sense_dmx(101.0, 102.0, 5, True, 100.0), "negre")
        self.assertEqual(estat_sense_dmx(109.0, 110.0, 5, True, 100.0), "negre")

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


class ProvesRegistreEstat(unittest.TestCase):
    def test_primer_cop_registra(self):
        from ardmx_media.main import cal_registrar_estat
        self.assertTrue(cal_registrar_estat(("a",), None, 10.0, None))

    def test_sense_canvis_nomes_cada_cinc_minuts(self):
        from ardmx_media.main import cal_registrar_estat
        self.assertFalse(cal_registrar_estat(("a",), ("a",), 299.0, 0.0))
        self.assertTrue(cal_registrar_estat(("a",), ("a",), 300.0, 0.0))

    def test_un_canvi_es_registra_de_seguida(self):
        from ardmx_media.main import cal_registrar_estat
        self.assertTrue(cal_registrar_estat(("b",), ("a",), 20.0, 10.0))
