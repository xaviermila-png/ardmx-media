import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.continguts import (EXTENSIONS_VISUAL, llista_audios, llista_efectes,
                                    llista_numerada, llista_visuals)


def crea(carpeta, *noms):
    for nom in noms:
        with open(os.path.join(carpeta, nom), "wb"):
            pass


class ProvesNumeracio(unittest.TestCase):
    def test_numero_del_prefix(self):
        with tempfile.TemporaryDirectory() as carpeta:
            crea(carpeta, "03_estrella.jpg", "5-campanes.mp4", "12 pastors.PNG")
            llista = llista_numerada(carpeta, EXTENSIONS_VISUAL)
            self.assertEqual(sorted(llista), [3, 5, 12])
            self.assertTrue(llista[3].endswith("03_estrella.jpg"))

    def test_sense_numero_s_ignora(self):
        with tempfile.TemporaryDirectory() as carpeta:
            crea(carpeta, "estrella.jpg", "1_ok.mp4")
            with self.assertLogs(level="WARNING"):
                llista = llista_numerada(carpeta, EXTENSIONS_VISUAL)
            self.assertEqual(list(llista), [1])

    def test_repetit_fa_servir_el_primer_alfabetic(self):
        with tempfile.TemporaryDirectory() as carpeta:
            crea(carpeta, "02_b.mp4", "02_a.jpg", "2_c.png")
            with self.assertLogs(level="WARNING"):
                llista = llista_numerada(carpeta, EXTENSIONS_VISUAL)
            self.assertTrue(llista[2].endswith("02_a.jpg"))

    def test_extensio_no_admesa(self):
        with tempfile.TemporaryDirectory() as carpeta:
            crea(carpeta, "01_text.txt", "02_so.mp3")
            self.assertEqual(llista_numerada(carpeta, EXTENSIONS_VISUAL), {})

    def test_fora_de_rang(self):
        with tempfile.TemporaryDirectory() as carpeta:
            crea(carpeta, "0_zero.jpg", "256_massa.jpg", "255_ultim.jpg")
            self.assertEqual(list(llista_numerada(carpeta, EXTENSIONS_VISUAL)), [255])

    def test_carpeta_inexistent(self):
        with tempfile.TemporaryDirectory() as arrel:
            self.assertEqual(llista_visuals(os.path.join(arrel, "no-hi-es")), {})


class ProvesCarpetesDeSo(unittest.TestCase):
    def test_audio_i_efectes(self):
        with tempfile.TemporaryDirectory() as general:
            for sub in ("audio", "efectes"):
                os.makedirs(os.path.join(general, sub))
            crea(os.path.join(general, "audio"), "01_grills.mp3", "02_ocells.wav", "03_video.mp4")
            crea(os.path.join(general, "efectes"), "01_bip.wav", "02_doble.mp3", "03_llamp.mp4",
                 "04_foto.jpg")
            self.assertEqual(sorted(llista_audios(general)), [1, 2])
            self.assertEqual(sorted(llista_efectes(general)), [1, 2, 3])

    def test_carpeta_que_no_existeix(self):
        with tempfile.TemporaryDirectory() as general:
            with self.assertLogs(level="WARNING"):
                self.assertEqual(llista_audios(general), {})


if __name__ == "__main__":
    unittest.main()
