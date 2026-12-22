import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.imatge import CapaImatge

A = "/srv/ardmx-media/visual/01_a.mp4"
B = "/srv/ardmx-media/visual/02_b.mp4"
FOTO = "/srv/ardmx-media/visual/03_foto.jpg"
CARTA = ("carta", None)
NEGRE = ("negre", None)


def fitxer(ruta):
    return ("fitxer", ruta)


class PantallaSimulada:
    """Registra les ordres i imita l'estat de l'mpv que importa a la capa."""

    def __init__(self):
        self.ordres = []
        self.acabat = False
        self.pausa = False
        self.bucle = True
        self.fitxer = "carta"
        self.posicio = 0

    def mostrar_carta(self):
        self.ordres.append("carta")
        self.fitxer = "carta"

    def mostrar_negra(self):
        self.ordres.append("negra")
        self.fitxer = "negra"

    def carregar(self, ruta, bucle, pausa):
        self.ordres.append(("carregar", ruta, bucle, pausa))
        self.fitxer, self.bucle, self.pausa = ruta, bucle, pausa
        self.posicio, self.acabat = 0, False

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
        self.bucle, self.pausa, self.posicio, self.acabat = True, False, 0, False

    def avança(self, segons):
        """Simula que el vídeo es reprodueix un temps."""
        if not self.pausa:
            self.posicio += segons

    def buida(self):
        ordres, self.ordres = self.ordres, []
        return ordres

    def carregar_efecte(self, ruta, bucle, inici=0.0):
        self.ordres.append(("efecte", ruta, bucle, inici))
        self.fitxer, self.bucle, self.pausa = ruta, bucle, False


class ProvesCapaImatge(unittest.TestCase):
    def setUp(self):
        self.pantalla = PantallaSimulada()
        self.capa = CapaImatge(self.pantalla)

    def aplica(self, objectiu, mode):
        self.capa.actualitza(objectiu, mode)
        return self.pantalla.buida()

    # --- Modes bàsics -----------------------------------------------------

    def test_mode_a_zero_es_bucle(self):
        # Amb el canal de mode a 0 (bucle) i només el visual programat, es veu.
        self.assertEqual(self.aplica(fitxer(A), "bucle"), [("carregar", A, True, False)])

    def test_mode_sense_valor_estable_es_bucle(self):
        self.assertEqual(self.aplica(fitxer(A), None), [("carregar", A, True, False)])

    def test_un_cop(self):
        self.assertEqual(self.aplica(fitxer(A), "un_cop"), [("carregar", A, False, False)])

    def test_stop_es_negre(self):
        self.aplica(fitxer(A), "bucle")
        self.assertEqual(self.aplica(fitxer(A), "stop"), ["negra"])
        self.assertEqual(self.capa.mostrant, NEGRE)

    def test_sense_canvis_no_envia_res(self):
        self.aplica(fitxer(A), "bucle")
        self.assertEqual(self.aplica(fitxer(A), "bucle"), [])

    def test_carta_i_negre(self):
        # L'mpv arrenca amb la imatge negra; la carta només surt sense DMX (22/12/2026).
        self.assertEqual(self.aplica(NEGRE, "bucle"), [])
        self.assertEqual(self.aplica(CARTA, "bucle"), ["carta"])
        self.assertEqual(self.aplica(NEGRE, "bucle"), ["negra"])

    # --- Pausa ------------------------------------------------------------

    def test_pausa_i_continua_des_don_era(self):
        self.aplica(fitxer(A), "bucle")
        self.pantalla.avança(5)
        self.assertEqual(self.aplica(fitxer(A), "pausa"), [("pausa", True)])
        self.pantalla.avança(5)
        self.assertEqual(self.pantalla.posicio, 5)
        self.assertEqual(self.aplica(fitxer(A), "bucle"), [("bucle", True), ("pausa", False)])
        self.assertEqual(self.pantalla.posicio, 5)  # no torna a començar

    def test_de_pausa_a_un_cop_continua(self):
        self.aplica(fitxer(A), "bucle")
        self.pantalla.avança(3)
        self.aplica(fitxer(A), "pausa")
        self.assertEqual(self.aplica(fitxer(A), "un_cop"), [("bucle", False), ("pausa", False)])
        self.assertEqual(self.pantalla.posicio, 3)

    # --- Stop -------------------------------------------------------------

    def test_de_stop_a_bucle_comenca_des_del_principi(self):
        self.aplica(fitxer(A), "bucle")
        self.pantalla.avança(7)
        self.assertEqual(self.aplica(fitxer(A), "stop"), ["negra"])
        self.assertEqual(self.aplica(fitxer(A), "bucle"), [("carregar", A, True, False)])
        self.assertEqual(self.pantalla.posicio, 0)

    def test_de_stop_a_un_cop_comenca_des_del_principi(self):
        self.aplica(fitxer(A), "stop")
        self.assertEqual(self.aplica(fitxer(A), "un_cop"), [("carregar", A, False, False)])

    def test_de_stop_a_pausa_continua_negre(self):
        self.aplica(fitxer(A), "bucle")
        self.aplica(fitxer(A), "stop")
        self.assertEqual(self.aplica(fitxer(A), "pausa"), [])
        self.assertEqual(self.capa.mostrant, NEGRE)
        # I de pausa a bucle: comença des del principi.
        self.assertEqual(self.aplica(fitxer(A), "bucle"), [("carregar", A, True, False)])

    def test_stop_amb_visual_nou_queda_negre(self):
        self.aplica(fitxer(A), "stop")
        self.assertEqual(self.aplica(fitxer(B), "stop"), [])
        self.assertEqual(self.aplica(fitxer(B), "pausa"), [])  # de stop a pausa: negre

    # --- D'un cop a bucle -------------------------------------------------

    def test_dun_cop_a_bucle_mentre_es_reprodueix_continua_sense_tall(self):
        self.aplica(fitxer(A), "un_cop")
        self.pantalla.avança(4)
        self.assertEqual(self.aplica(fitxer(A), "bucle"), [("bucle", True), ("pausa", False)])
        self.assertEqual(self.pantalla.posicio, 4)

    def test_dun_cop_acabat_a_bucle_torna_a_comencar(self):
        self.aplica(fitxer(A), "un_cop")
        self.pantalla.avança(30)
        self.pantalla.acabat = True  # aturat a l'última imatge
        self.assertEqual(self.aplica(fitxer(A), "bucle"), ["reiniciar"])
        self.assertEqual(self.pantalla.posicio, 0)
        self.assertTrue(self.pantalla.bucle)

    def test_un_cop_acabat_es_queda_a_lultima_imatge(self):
        self.aplica(fitxer(A), "un_cop")
        self.pantalla.acabat = True
        # Mentre no canviï res, no s'envia cap ordre (keep-open la manté).
        self.assertEqual(self.aplica(fitxer(A), "un_cop"), [])

    def test_de_bucle_a_un_cop(self):
        self.aplica(fitxer(A), "bucle")
        self.assertEqual(self.aplica(fitxer(A), "un_cop"), [("bucle", False), ("pausa", False)])

    # --- Visual nou -------------------------------------------------------

    def test_visual_nou_comenca_des_del_principi(self):
        self.aplica(fitxer(A), "bucle")
        self.pantalla.avança(9)
        self.assertEqual(self.aplica(fitxer(B), "bucle"), [("carregar", B, True, False)])
        self.assertEqual(self.pantalla.posicio, 0)

    def test_visual_nou_en_pausa_es_queda_a_la_primera_imatge(self):
        self.aplica(fitxer(A), "bucle")
        self.aplica(fitxer(A), "pausa")
        self.assertEqual(self.aplica(fitxer(B), "pausa"), [("carregar", B, False, True)])
        # En passar a bucle, comença des de la primera imatge.
        self.assertEqual(self.aplica(fitxer(B), "bucle"), [("bucle", True), ("pausa", False)])
        self.assertEqual(self.pantalla.posicio, 0)

    def test_visual_nou_en_un_cop(self):
        self.aplica(fitxer(A), "bucle")
        self.assertEqual(self.aplica(fitxer(B), "un_cop"), [("carregar", B, False, False)])

    def test_visual_nou_en_pausa_despres_del_negre(self):
        self.aplica(NEGRE, "pausa")
        self.assertEqual(self.aplica(fitxer(A), "pausa"), [("carregar", A, False, True)])

    def test_tornar_al_mateix_visual_el_torna_a_comencar(self):
        self.aplica(fitxer(A), "bucle")
        self.aplica(fitxer(B), "bucle")
        self.assertEqual(self.aplica(fitxer(A), "bucle"), [("carregar", A, True, False)])

    # --- Fotos ------------------------------------------------------------

    def test_foto_en_tots_els_modes_excepte_stop(self):
        for mode in ("bucle", "un_cop", "pausa"):
            capa = CapaImatge(PantallaSimulada())
            capa.actualitza(fitxer(FOTO), mode)
            self.assertEqual(capa.mostrant, fitxer(FOTO), mode)
        self.aplica(fitxer(FOTO), "bucle")
        self.assertEqual(self.aplica(fitxer(FOTO), "stop"), ["negra"])

    def test_foto_de_un_cop_a_bucle_no_es_recarrega(self):
        self.aplica(fitxer(FOTO), "un_cop")
        ordres = self.aplica(fitxer(FOTO), "bucle")
        self.assertNotIn("negra", ordres)
        self.assertFalse(any(isinstance(o, tuple) and o[0] == "carregar" for o in ordres))

    # --- Sense DMX --------------------------------------------------------

    def test_carta_i_tornada_del_dmx_comenca_des_del_principi(self):
        self.aplica(fitxer(A), "bucle")
        self.pantalla.avança(12)
        self.assertEqual(self.aplica(CARTA, "bucle"), ["carta"])
        self.assertEqual(self.aplica(fitxer(A), "bucle"), [("carregar", A, True, False)])
        self.assertEqual(self.pantalla.posicio, 0)

    def test_tornada_del_dmx_en_pausa_primera_imatge(self):
        self.aplica(fitxer(A), "stop")
        self.aplica(CARTA, "stop")
        self.assertEqual(self.aplica(fitxer(A), "pausa"), [("carregar", A, False, True)])

    # --- Errors de l'mpv --------------------------------------------------

    def test_error_es_reintenta(self):
        class PantallaQueFalla(PantallaSimulada):
            fallades = 1

            def carregar(self, ruta, bucle, pausa):
                if self.fallades:
                    self.fallades -= 1
                    raise ConnectionError("mpv no respon")
                super().carregar(ruta, bucle, pausa)

        pantalla = PantallaQueFalla()
        capa = CapaImatge(pantalla)
        with self.assertRaises(ConnectionError):
            capa.actualitza(fitxer(A), "bucle")
        self.assertEqual(capa.mostrant, NEGRE)
        capa.actualitza(fitxer(A), "bucle")
        self.assertEqual(capa.mostrant, fitxer(A))



from ardmx_media.imatge import FosImatge
from ardmx_media.main import nivells_imatge


LLAMP = "/srv/ardmx-media/efectes/03_llamp.mp4"


def efecte(dispar=1):
    return ("efecte", (LLAMP, dispar))


class ProvesImatgeEfecte(unittest.TestCase):
    """Pas 7: la imatge d'un efecte .mp4 amb el Visual a 0."""

    def setUp(self):
        self.pantalla = PantallaSimulada()
        self.capa = CapaImatge(self.pantalla)
        self.capa.actualitza(NEGRE, "bucle")
        self.pantalla.buida()

    def test_es_carrega_sense_so_des_d_on_sona(self):
        self.capa.actualitza(efecte(), "bucle", bucle_efecte=False, inici_efecte=lambda: 1.2)
        self.assertEqual(self.pantalla.buida(), [("efecte", LLAMP, False, 1.2)])

    def test_no_es_torna_a_carregar(self):
        self.capa.actualitza(efecte(), "bucle")
        self.pantalla.buida()
        self.assertFalse(self.capa.actualitza(efecte(), "bucle"))
        self.assertEqual(self.pantalla.buida(), [])

    def test_un_dispar_nou_torna_a_comencar(self):
        self.capa.actualitza(efecte(1), "bucle")
        self.pantalla.buida()
        self.capa.actualitza(efecte(2), "bucle", inici_efecte=lambda: 0.0)
        self.assertEqual(self.pantalla.buida(), [("efecte", LLAMP, False, 0.0)])

    def test_canvi_de_mode_de_l_efecte(self):
        self.capa.actualitza(efecte(), "bucle", bucle_efecte=False)
        self.pantalla.buida()
        self.capa.actualitza(efecte(), "bucle", bucle_efecte=True)
        self.assertEqual(self.pantalla.buida(), [("bucle", True)])

    def test_en_acabar_torna_el_negre(self):
        self.capa.actualitza(efecte(), "bucle")
        self.pantalla.buida()
        self.capa.actualitza(NEGRE, "bucle")
        self.assertEqual(self.pantalla.buida(), ["negra"])

    def test_un_visual_substitueix_l_efecte(self):
        self.capa.actualitza(efecte(), "bucle")
        self.pantalla.buida()
        self.capa.actualitza(fitxer(FOTO), "bucle")
        self.assertEqual(self.pantalla.buida(), [("carregar", FOTO, True, False)])


class ProvesFos(unittest.TestCase):
    def setUp(self):
        self.fos = FosImatge()
        # Arrenca amb DMX i el visual A ja en pantalla, sense fos.
        self.fos.actualitza(0.0, NEGRE, 0)
        self.fos.actualitza(0.0, fitxer(A), 0)

    def test_sense_fos_canvi_directe(self):
        self.assertEqual(self.fos.actualitza(1.0, fitxer(B), 0), (fitxer(B), 1.0))

    def test_fos_a_negre_i_dentrada_amb_la_meitat_de_la_durada(self):
        fos = self.fos
        self.assertEqual(fos.actualitza(10.0, fitxer(B), 4.0), (fitxer(A), 1.0))
        self.assertEqual(fos.actualitza(11.0, fitxer(B), 4.0), (fitxer(A), 0.5))
        # Arriba a negre: A continua carregat, en negre ferm.
        self.assertEqual(fos.actualitza(12.0, fitxer(B), 4.0), (fitxer(A), 0.0))
        self.assertEqual(fos.actualitza(12.05, fitxer(B), 4.0), (fitxer(A), 0.0))
        # Passat el negre ferm, canvi de fitxer; es queda a negre fins a la primera imatge.
        self.assertEqual(fos.actualitza(12.1, fitxer(B), 4.0, llesta=False), (fitxer(B), 0.0))
        self.assertEqual(fos.actualitza(12.6, fitxer(B), 4.0, llesta=False), (fitxer(B), 0.0))
        # La pujada compta des que la imatge és a la pantalla.
        self.assertEqual(fos.actualitza(12.7, fitxer(B), 4.0, llesta=True), (fitxer(B), 0.0))
        self.assertEqual(fos.actualitza(13.7, fitxer(B), 4.0), (fitxer(B), 0.5))
        self.assertEqual(fos.actualitza(14.7, fitxer(B), 4.0), (fitxer(B), 1.0))
        self.assertEqual(fos.estat, "quiet")
        self.assertFalse(fos.espera_esgotada)

    def test_el_canvi_de_fitxer_no_consulta_lestat_anterior(self):
        # A la volta del canvi de fitxer, `llesta` encara parla del fitxer d'abans.
        fos = self.fos
        fos.actualitza(0.0, fitxer(B), 2.0)
        fos.actualitza(1.0, fitxer(B), 2.0)
        self.assertEqual(fos.actualitza(1.1, fitxer(B), 2.0, llesta=True), (fitxer(B), 0.0))
        self.assertEqual(fos.estat, "esperant")

    def test_sense_primera_imatge_puja_al_cap_de_lespera_maxima(self):
        fos = self.fos
        fos.actualitza(0.0, fitxer(B), 2.0)
        fos.actualitza(1.0, fitxer(B), 2.0)
        fos.actualitza(1.1, fitxer(B), 2.0, llesta=False)
        self.assertEqual(fos.actualitza(4.0, fitxer(B), 2.0, llesta=False), (fitxer(B), 0.0))
        self.assertEqual(fos.estat, "esperant")
        fos.actualitza(4.1, fitxer(B), 2.0, llesta=False)
        self.assertEqual(fos.estat, "pujant")
        self.assertTrue(fos.espera_esgotada)
        self.assertEqual(fos.actualitza(5.1, fitxer(B), 2.0, llesta=False), (fitxer(B), 1.0))

    def test_un_altre_visual_mentre_espera(self):
        fos = self.fos
        fos.actualitza(0.0, fitxer(B), 2.0)
        fos.actualitza(1.0, fitxer(B), 2.0)
        fos.actualitza(1.1, fitxer(B), 2.0, llesta=False)
        self.assertEqual(fos.actualitza(1.3, fitxer(FOTO), 2.0, llesta=False), (fitxer(FOTO), 0.0))
        self.assertEqual(fos.estat, "esperant")
        # El «llesta» d'aquesta volta encara és de B: no compta.
        self.assertEqual(fos.actualitza(1.3, fitxer(FOTO), 2.0, llesta=False), (fitxer(FOTO), 0.0))
        fos.actualitza(1.5, fitxer(FOTO), 2.0, llesta=True)
        self.assertEqual(fos.actualitza(2.5, fitxer(FOTO), 2.0), (fitxer(FOTO), 1.0))

    def test_al_negre_mentre_espera(self):
        fos = self.fos
        fos.actualitza(0.0, fitxer(B), 2.0)
        fos.actualitza(1.0, fitxer(B), 2.0)
        fos.actualitza(1.1, fitxer(B), 2.0, llesta=False)
        self.assertEqual(fos.actualitza(1.2, NEGRE, 2.0, llesta=False), (NEGRE, 0.0))
        self.assertEqual(fos.estat, "quiet")

    def test_tornar_al_visual_durant_el_negre_ferm(self):
        fos = self.fos
        fos.actualitza(0.0, fitxer(B), 2.0)
        fos.actualitza(1.0, fitxer(B), 2.0)           # A a negre, encara carregat
        self.assertEqual(fos.actualitza(1.05, fitxer(A), 2.0), (fitxer(A), 0.0))
        self.assertEqual(fos.actualitza(2.1, fitxer(A), 2.0), (fitxer(A), 1.0))

    def test_del_negre_nomes_fos_dentrada(self):
        fos = FosImatge()
        fos.actualitza(0.0, NEGRE, 0)
        self.assertEqual(fos.actualitza(5.0, fitxer(A), 2.0), (fitxer(A), 0.0))
        self.assertEqual(fos.actualitza(5.2, fitxer(A), 2.0, llesta=False), (fitxer(A), 0.0))
        self.assertEqual(fos.actualitza(5.3, fitxer(A), 2.0, llesta=True), (fitxer(A), 0.0))
        self.assertEqual(fos.actualitza(5.8, fitxer(A), 2.0), (fitxer(A), 0.5))
        self.assertEqual(fos.actualitza(6.3, fitxer(A), 2.0), (fitxer(A), 1.0))

    def test_al_negre_nomes_fos_a_negre(self):
        fos = self.fos
        fos.actualitza(0.0, NEGRE, 2.0)
        self.assertEqual(fos.actualitza(0.5, NEGRE, 2.0), (fitxer(A), 0.5))
        self.assertEqual(fos.actualitza(1.0, NEGRE, 2.0), (NEGRE, 0.0))
        self.assertEqual(fos.estat, "quiet")

    def test_canvi_durant_el_fos_dentrada_no_fa_salts(self):
        fos = self.fos
        fos.actualitza(0.0, fitxer(B), 2.0)
        fos.actualitza(1.0, fitxer(B), 2.0)           # A a negre
        fos.actualitza(1.1, fitxer(B), 2.0)           # B carregat a 0
        fos.actualitza(1.2, fitxer(B), 2.0)           # B ja és a la pantalla: puja
        _, nivell = fos.actualitza(1.7, fitxer(B), 2.0)
        self.assertAlmostEqual(nivell, 0.5)
        # Ara arriba C: baixa des de 0,5, no des d'1.
        self.assertEqual(fos.actualitza(1.7, fitxer(FOTO), 2.0), (fitxer(B), 0.5))
        self.assertEqual(fos.actualitza(1.95, fitxer(FOTO), 2.0), (fitxer(B), 0.25))
        self.assertEqual(fos.actualitza(2.2, fitxer(FOTO), 2.0), (fitxer(B), 0.0))
        self.assertEqual(fos.actualitza(2.3, fitxer(FOTO), 2.0), (fitxer(FOTO), 0.0))

    def test_tornar_al_visual_durant_el_fos_a_negre(self):
        fos = self.fos
        fos.actualitza(0.0, fitxer(B), 2.0)
        fos.actualitza(0.5, fitxer(B), 2.0)           # A a 0,5
        self.assertEqual(fos.actualitza(0.5, fitxer(A), 2.0), (fitxer(A), 0.5))
        self.assertEqual(fos.actualitza(1.0, fitxer(A), 2.0), (fitxer(A), 1.0))

    def test_carta_sempre_directa(self):
        fos = self.fos
        fos.actualitza(0.0, fitxer(B), 4.0)
        self.assertEqual(fos.actualitza(0.5, CARTA, 4.0), (CARTA, 1.0))
        self.assertEqual(fos.actualitza(9.0, fitxer(A), 4.0), (fitxer(A), 1.0))


class ProvesNivells(unittest.TestCase):
    def test_brillantor_i_volum(self):
        self.assertEqual(nivells_imatge(fitxer(A), 1.0, 255, 255), (1.0, 1.0))
        self.assertEqual(nivells_imatge(fitxer(A), 1.0, 0, 0), (0.0, 0.0))
        self.assertEqual(nivells_imatge(fitxer(A), 0.5, 255, 51), (0.5, 0.1))

    def test_carta_sencera_i_muda(self):
        self.assertEqual(nivells_imatge(CARTA, 0.3, 0, 255), (1.0, 0.0))


if __name__ == "__main__":
    unittest.main()
