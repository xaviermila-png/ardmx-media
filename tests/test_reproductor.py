import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.reproductor import Pantalla, arguments_mpv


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

    def test_arguments_mpv(self):
        args = arguments_mpv("/opt/ardmx-media/carta.png", "/run/ardmx-media/mpv.sock")
        self.assertEqual(args[0], "mpv")
        self.assertIn("--vo=gpu", args)
        self.assertIn("--gpu-context=drm", args)
        self.assertIn("--hwdec=no", args)
        self.assertIn("--drm-connector=HDMI-A-1", args)
        self.assertIn("--idle=yes", args)
        self.assertIn("--image-display-duration=inf", args)
        self.assertIn("--input-ipc-server=/run/ardmx-media/mpv.sock", args)
        # Vídeos en bucle i amb so (subpas 2c)
        self.assertIn("--loop-file=inf", args)
        self.assertNotIn("--audio=no", args)
        # Sense Weston: cap opció de Wayland
        self.assertFalse(any("wayland" in arg for arg in args))
        # La carta és el fitxer inicial
        self.assertEqual(args[-1], "/opt/ardmx-media/carta.png")

    def test_iniciar_sense_carta_falla(self):
        with tempfile.TemporaryDirectory() as directori:
            pantalla = Pantalla(os.path.join(directori, "negra.ppm"),
                                os.path.join(directori, "no-hi-es.png"),
                                os.path.join(directori, "mpv.sock"))
            with self.assertRaises(FileNotFoundError):
                pantalla.iniciar()
            self.assertFalse(pantalla.viu())


if __name__ == "__main__":
    unittest.main()
