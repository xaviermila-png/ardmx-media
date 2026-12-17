import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.reproductor import Pantalla


class ProvesPantalla(unittest.TestCase):
    def test_negra_pura(self):
        with tempfile.TemporaryDirectory() as directori:
            ruta = os.path.join(directori, "negra.ppm")
            pantalla = Pantalla(ruta, os.path.join(directori, "carta.png"),
                                os.path.join(directori, "mpv.sock"))

            pantalla.generar_negra()

            from PIL import Image
            with Image.open(ruta) as imatge:
                self.assertEqual(imatge.mode, "RGB")
                self.assertEqual(imatge.size, (16, 16))
                self.assertTrue(all(pixel == (0, 0, 0)
                                    for pixel in imatge.getdata()))

    def test_carta_generada(self):
        with tempfile.TemporaryDirectory() as directori:
            ruta = os.path.join(directori, "carta.png")
            pantalla = Pantalla(os.path.join(directori, "negra.ppm"), ruta,
                                os.path.join(directori, "mpv.sock"))

            pantalla.generar_carta(adreca=487, amb_senyal=False,
                                   trames_s=0, clips=12, efectes=3)

            from PIL import Image
            with Image.open(ruta) as imatge:
                self.assertEqual(imatge.size, (1920, 1080))
                self.assertEqual(imatge.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
