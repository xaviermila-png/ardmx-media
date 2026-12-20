import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.reproductor import OPCIONS_FOTO, Pantalla, arguments_mpv, ordre_fitxer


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
        # Mode un cop: es queda a l'última imatge (pas 4)
        self.assertIn("--keep-open=yes", args)
        # Sempre 1920x1080, encara que la pantalla estigui apagada en arrencar
        self.assertIn("--drm-mode=1920x1080", args)
        sense_mode = arguments_mpv("/opt/ardmx-media/carta.png", "/run/ardmx-media/mpv.sock", None)
        self.assertFalse(any(arg.startswith("--drm-mode") for arg in sense_mode))
        self.assertNotIn("--audio=no", args)
        # So pel DAC amb mescla per defecte; HDMI només si es demana (pas 6)
        self.assertIn("--audio-device=alsa/ardmx_dac", args)
        hdmi = arguments_mpv("/opt/ardmx-media/carta.png", "/run/ardmx-media/mpv.sock",
                             sortida_so="hdmi")
        self.assertIn("--audio-device=alsa/default:CARD=vc4hdmi", hdmi)
        self.assertNotIn("--audio-device=alsa/ardmx_dac", hdmi)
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


    def test_foto_es_redueix(self):
        for ruta in ("/v/03_estrella.jpg", "/v/04_cel.PNG"):
            self.assertEqual(ordre_fitxer(ruta), ["loadfile", ruta, "replace", -1, OPCIONS_FOTO])
        self.assertIn("1920:1080", OPCIONS_FOTO)

    def test_video_sense_filtre(self):
        self.assertEqual(ordre_fitxer("/v/01_pastors.mp4"), ["loadfile", "/v/01_pastors.mp4", "replace"])



class ProvesNivellsMpv(unittest.TestCase):
    def ordres(self, metode, valor):
        from ardmx_media.reproductor import Pantalla
        pantalla = Pantalla()
        enviades = []
        pantalla.ordre = lambda *args: enviades.append(args)
        getattr(pantalla, metode)(valor)
        return enviades

    def test_brillantor_amb_contrast(self):
        self.assertEqual(self.ordres("posar_brillantor", 1.0), [("set_property", "contrast", 0.0)])
        self.assertEqual(self.ordres("posar_brillantor", 0.0), [("set_property", "contrast", -100.0)])
        self.assertEqual(self.ordres("posar_brillantor", 0.5), [("set_property", "contrast", -50.0)])
        self.assertEqual(self.ordres("posar_brillantor", 7), [("set_property", "contrast", 0.0)])

    def test_volum(self):
        self.assertEqual(self.ordres("posar_volum", 1.0), [("set_property", "volume", 100.0)])
        self.assertEqual(self.ordres("posar_volum", 0.0), [("set_property", "volume", 0.0)])


if __name__ == "__main__":
    unittest.main()
