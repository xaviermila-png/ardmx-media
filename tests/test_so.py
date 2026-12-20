import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.so import CapaSo

GRILLS = "/srv/ardmx-media/audio/01_grills.mp3"
OCELLS = "/srv/ardmx-media/audio/02_ocells.mp3"
CARTA = ("carta", None)
SILENCI = ("negre", None)


def fitxer(ruta):
    return ("fitxer", ruta)


class AudioSimulat:
    def __init__(self, nom):
        self.nom = nom
        self.ordres = []
        self.fitxer = None
        self.volum = None
        self.acabat = False
        self.pausa = False
        self.bucle = True

    def silenci(self):
        self.ordres.append("silenci")
        self.fitxer = None

    mostrar_negra = silenci
    mostrar_carta = silenci

    def carregar(self, ruta, bucle, pausa):
        self.ordres.append(("carregar", ruta, bucle, pausa))
        self.fitxer, self.bucle, self.pausa, self.acabat = ruta, bucle, pausa, False

    def posar_bucle(self, bucle):
        self.ordres.append(("bucle", bucle))
        self.bucle = bucle

    def posar_pausa(self, pausa):
        self.ordres.append(("pausa", pausa))
        self.pausa = pausa

    def ha_acabat(self):
        return self.acabat

    def reiniciar_en_bucle(self):
        self.ordres.append("reiniciar")
        self.bucle, self.pausa, self.acabat = True, False, False

    def posar_volum(self, nivell):
        self.volum = nivell


class ProvesCapaSo(unittest.TestCase):
    def setUp(self):
        self.a = AudioSimulat("A")
        self.b = AudioSimulat("B")
        self.capa = CapaSo(self.a, self.b)

    def pas(self, t, objectiu, mode="bucle", durada=0.0, volum=255):
        self.capa.actualitza(t, objectiu, mode, durada, volum)

    def sonen(self):
        return sorted(f for f in (self.a.fitxer, self.b.fitxer) if f)

    def test_arrencada_sense_dmx_silenci(self):
        self.pas(0, CARTA)
        self.assertEqual(self.sonen(), [])
        self.assertEqual(self.a.volum, 0.0)

    def test_audio_directe_en_bucle_amb_volum(self):
        self.pas(0, CARTA)
        self.pas(1, fitxer(GRILLS), volum=128)
        self.assertEqual(self.sonen(), [GRILLS])
        self.assertTrue(self.a.bucle)
        self.assertAlmostEqual(self.a.volum, round(128 / 255, 4))

    def test_volum_abans_de_carregar(self):
        registre = []
        self.a.posar_volum = lambda n: registre.append(("volum", n))
        carregar = self.a.carregar
        self.a.carregar = lambda *ar, **k: (registre.append("carregar"), carregar(*ar, **k))
        self.pas(0, CARTA)
        self.pas(1, fitxer(GRILLS))
        self.assertLess(registre.index(("volum", 1.0)), registre.index("carregar"))

    def test_audio_zero_silenci(self):
        self.pas(0, fitxer(GRILLS))
        self.pas(1, SILENCI)
        self.assertEqual(self.sonen(), [])

    def test_modes_com_la_imatge(self):
        self.pas(0, fitxer(GRILLS), mode="bucle")
        self.pas(1, fitxer(GRILLS), mode="pausa")
        self.assertTrue(self.a.pausa)
        self.pas(2, fitxer(GRILLS), mode="un_cop")
        self.assertFalse(self.a.pausa)
        self.assertFalse(self.a.bucle)
        self.pas(3, fitxer(GRILLS), mode="stop")
        self.assertEqual(self.sonen(), [])
        self.pas(4, fitxer(GRILLS), mode="bucle")
        self.assertEqual(self.a.ordres[-1], ("carregar", GRILLS, True, False))

    def test_fos_encadenat_les_dues_sonen_alhora(self):
        self.pas(0, fitxer(GRILLS), durada=0)
        self.pas(10, fitxer(OCELLS), durada=4)
        self.assertEqual(self.sonen(), sorted([GRILLS, OCELLS]))
        self.assertEqual(self.a.volum, 1.0)
        self.assertEqual(self.b.volum, 0.0)
        self.pas(12, fitxer(OCELLS), durada=4)
        self.assertAlmostEqual(self.a.volum, 0.5)
        self.assertAlmostEqual(self.b.volum, 0.5)
        self.pas(14, fitxer(OCELLS), durada=4)
        self.assertEqual(self.b.volum, 1.0)
        self.assertEqual(self.a.volum, 0.0)
        # El reproductor apagat s'atura
        self.assertEqual(self.sonen(), [OCELLS])

    def test_fos_volum_del_canal(self):
        self.pas(0, fitxer(GRILLS), durada=0, volum=102)
        self.pas(10, fitxer(OCELLS), durada=2, volum=102)
        self.pas(11, fitxer(OCELLS), durada=2, volum=102)
        self.assertAlmostEqual(self.a.volum, round(0.4 * 0.5, 4))
        self.assertAlmostEqual(self.b.volum, round(0.4 * 0.5, 4))

    def test_fos_des_de_silenci_i_cap_a_silenci(self):
        self.pas(0, SILENCI, durada=0)
        self.pas(1, fitxer(GRILLS), durada=2)
        self.pas(2, fitxer(GRILLS), durada=2)
        veu = self.capa.veu_activa
        self.assertAlmostEqual(veu.nivell, 0.5)
        self.pas(3, fitxer(GRILLS), durada=2)
        self.pas(4, SILENCI, durada=2)
        self.assertEqual(self.sonen(), [GRILLS])
        self.pas(5, SILENCI, durada=2)
        self.pas(6, SILENCI, durada=2)
        self.assertEqual(self.sonen(), [])

    def test_tornar_a_l_anterior_durant_el_fos_no_talla(self):
        self.pas(0, fitxer(GRILLS), durada=0)
        self.pas(10, fitxer(OCELLS), durada=4)
        self.pas(11, fitxer(OCELLS), durada=4)   # grills a 0,75
        carregues = sum(1 for o in self.a.ordres if o[0] == "carregar")
        self.pas(11, fitxer(GRILLS), durada=4)
        # Els grills no es tornen a carregar: pugen des d'on eren
        self.assertEqual(sum(1 for o in self.a.ordres if o[0] == "carregar"), carregues)
        self.pas(12, fitxer(GRILLS), durada=4)
        self.assertAlmostEqual(self.a.volum, 1.0)

    def test_tercer_audio_durant_el_fos(self):
        tercer = "/srv/ardmx-media/audio/03_vent.mp3"
        self.pas(0, fitxer(GRILLS), durada=0)
        self.pas(10, fitxer(OCELLS), durada=4)
        self.pas(11, fitxer(tercer), durada=4)
        # El reproductor dels grills (que s'apagava) passa al vent, des de silenci
        self.assertEqual(self.a.fitxer, tercer)
        self.assertEqual(self.b.fitxer, OCELLS)
        self.assertEqual(self.a.volum, 0.0)

    def test_sense_dmx_silenci_i_en_tornar_des_del_principi(self):
        self.pas(0, fitxer(GRILLS), durada=0)
        self.pas(5, CARTA, durada=4)
        self.assertEqual(self.sonen(), [])
        n = len(self.a.ordres) + len(self.b.ordres)
        self.pas(6, fitxer(GRILLS), durada=4)
        self.assertEqual(self.sonen(), [GRILLS])
        # Sense fos en tornar el DMX: a tot volum de seguida
        self.assertIn(1.0, (self.a.volum, self.b.volum))
        self.assertGreater(len(self.a.ordres) + len(self.b.ordres), n)

    def test_independent_de_la_imatge(self):
        # La capa de so no depèn de res de la imatge: només del seu objectiu.
        self.pas(0, fitxer(GRILLS))
        self.pas(1, fitxer(GRILLS))
        self.assertEqual(sum(1 for o in self.a.ordres if o[0] == "carregar"), 1)


if __name__ == "__main__":
    unittest.main()
