import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.efectes import CapaEfectes
from ardmx_media.main import amb_imatge_efecte, objectiu_so

BIP = "/srv/ardmx-media/efectes/01_bip.wav"
DOBLE = "/srv/ardmx-media/efectes/02_doble_bip.mp3"
LLAMP = "/srv/ardmx-media/efectes/03_llamp.mp4"
EFECTES = {1: BIP, 2: DOBLE, 3: LLAMP}


class EfectesSimulat:
    def __init__(self):
        self.ordres = []
        self.fitxer = None
        self.bucle = None
        self.volum = None

    def carregar(self, ruta, bucle, pausa):
        self.ordres.append(("carregar", ruta, bucle))
        self.fitxer, self.bucle = ruta, bucle

    def silenci(self):
        self.ordres.append("silenci")
        self.fitxer = None

    def posar_bucle(self, bucle):
        self.ordres.append(("bucle", bucle))
        self.bucle = bucle

    def posar_volum(self, nivell):
        self.volum = nivell

    def inactiu(self):
        return self.fitxer is None

    def acaba(self):
        self.fitxer = None


class ProvesCapaEfectes(unittest.TestCase):
    def setUp(self):
        self.rep = EfectesSimulat()
        self.capa = CapaEfectes(self.rep)
        self.t = 0.0

    def pas(self, valor, mode="un_cop", volum=255, sense_dmx=False, dt=0.1):
        self.t += dt
        return self.capa.actualitza(self.t, sense_dmx, valor,
                                    EFECTES.get(valor) if valor else None, mode, volum)

    def carregues(self):
        return [o for o in self.rep.ordres if o[0] == "carregar"]

    def test_es_dispara_en_passar_de_0_a_un_valor(self):
        self.pas(0)
        self.pas(1)
        self.assertEqual(self.carregues(), [("carregar", BIP, False)])
        self.assertTrue(self.capa.sonant)

    def test_el_mateix_valor_no_es_repeteix(self):
        self.pas(0)
        self.pas(1)
        self.rep.acaba()
        for _ in range(20):
            self.pas(1)
        self.assertEqual(len(self.carregues()), 1)
        self.assertFalse(self.capa.sonant)

    def test_per_repetir_ha_de_passar_per_0(self):
        self.pas(0)
        self.pas(1)
        self.pas(0)
        self.pas(1)
        self.assertEqual(len(self.carregues()), 2)

    def test_canvi_a_un_altre_efecte_el_substitueix(self):
        self.pas(0)
        self.pas(1)
        self.pas(2)
        self.assertEqual(self.carregues()[-1], ("carregar", DOBLE, False))

    def test_un_cop_no_s_atura_en_tornar_a_0(self):
        self.pas(0)
        self.pas(2)
        self.pas(0)
        self.assertNotIn("silenci", self.rep.ordres)
        self.assertTrue(self.capa.sonant)

    def test_bucle_s_atura_en_tornar_a_0(self):
        self.pas(0, mode="bucle")
        self.pas(1, mode="bucle")
        self.assertEqual(self.carregues(), [("carregar", BIP, True)])
        self.pas(0, mode="bucle")
        self.assertIn("silenci", self.rep.ordres)
        self.assertFalse(self.capa.sonant)

    def test_canvi_de_mode_mentre_sona(self):
        self.pas(0)
        self.pas(1, mode="bucle")
        self.pas(1, mode="un_cop")
        self.assertEqual(self.rep.ordres[-1], ("bucle", False))

    def test_efecte_inexistent_com_el_0(self):
        self.pas(0, mode="bucle")
        self.pas(1, mode="bucle")
        self.pas(9, mode="bucle")
        self.assertIn("silenci", self.rep.ordres)
        self.assertEqual(len(self.carregues()), 1)

    def test_volum(self):
        self.pas(0, volum=51)
        self.assertAlmostEqual(self.rep.volum, 0.2)

    def test_detecta_el_final_despres_del_marge(self):
        self.pas(0)
        self.pas(1)
        self.rep.acaba()
        self.pas(1, dt=0.2)
        self.assertTrue(self.capa.sonant)   # encara dins del marge d'inici
        self.pas(1, dt=0.5)
        self.assertFalse(self.capa.sonant)

    def test_sense_dmx_s_atura_i_un_cop_no_es_repeteix(self):
        self.pas(0)
        self.pas(2)
        self.pas(2, sense_dmx=True)
        self.assertIn("silenci", self.rep.ordres)
        self.pas(2)
        self.assertEqual(len(self.carregues()), 1)

    def test_sense_dmx_el_bucle_torna_a_sonar(self):
        self.pas(0, mode="bucle")
        self.pas(2, mode="bucle")
        self.pas(2, mode="bucle", sense_dmx=True)
        self.pas(2, mode="bucle")
        self.assertEqual(len(self.carregues()), 2)
        self.assertTrue(self.capa.sonant)

    def test_imatge_mp4(self):
        self.pas(0)
        self.pas(1)
        self.assertIsNone(self.capa.imatge_mp4())
        self.pas(3)
        self.assertEqual(self.capa.imatge_mp4(), ("efecte", (LLAMP, self.capa.dispar)))
        dispar = self.capa.dispar
        self.pas(0)
        self.pas(3)
        self.assertNotEqual(self.capa.imatge_mp4()[1][1], dispar)


class ProvesImatgeEfecte(unittest.TestCase):
    EFECTE = ("efecte", (LLAMP, 1))

    def test_amb_visual_0_es_veu(self):
        self.assertEqual(amb_imatge_efecte(("negre", None), 0.0, "negre", self.EFECTE),
                         (self.EFECTE, 1.0))

    def test_amb_un_visual_no_interromp(self):
        foto = ("fitxer", "/srv/ardmx-media/visual/03_estrella.jpg")
        self.assertEqual(amb_imatge_efecte(foto, 1.0, "negre", self.EFECTE), (foto, 1.0))

    def test_sense_dmx_la_carta(self):
        self.assertEqual(amb_imatge_efecte(("carta", None), 1.0, "carta", self.EFECTE),
                         (("carta", None), 1.0))

    def test_sense_efecte(self):
        self.assertEqual(amb_imatge_efecte(("negre", None), 1.0, "negre", None),
                         (("negre", None), 1.0))


class ProvesObjectiuSo(unittest.TestCase):
    AUDIOS = {1: "/a/01.mp3"}

    def test_objectius(self):
        self.assertEqual(objectiu_so("carta", 1, self.AUDIOS), ("carta", None))
        self.assertEqual(objectiu_so("negre", 0, self.AUDIOS), ("negre", None))
        self.assertEqual(objectiu_so("negre", None, self.AUDIOS), ("negre", None))
        self.assertEqual(objectiu_so("negre", 7, self.AUDIOS), ("negre", None))
        self.assertEqual(objectiu_so("negre", 1, self.AUDIOS), ("fitxer", "/a/01.mp3"))


if __name__ == "__main__":
    unittest.main()
