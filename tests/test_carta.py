import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from PIL import Image


class ProvesCarta(unittest.TestCase):
    def test_carta_tamany(self):
        ruta = os.path.join(os.path.dirname(os.path.dirname(__file__)), "carta.png")
        with Image.open(ruta) as imatge:
            self.assertEqual(imatge.size, (1920, 1080))
            self.assertEqual(imatge.mode, "RGB")

    def test_logo_quadrat_no_deformat(self):
        ruta = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logo.png")
        with Image.open(ruta) as logo:
            self.assertEqual(logo.width, logo.height)


if __name__ == "__main__":
    unittest.main()
