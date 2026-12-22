import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.reproductor import (OPCIONS_FOTO, Pantalla, ReproductorAudio, arguments_audio,
                                     arguments_mpv, ordre_fitxer)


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
        self.assertIn("--load-scripts=no", args)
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



class ProvesPas7(unittest.TestCase):
    def test_opcions_per_fitxer(self):
        self.assertEqual(ordre_fitxer("/e/03_llamp.mp4", "aid=no"),
                         ["loadfile", "/e/03_llamp.mp4", "replace", -1, "aid=no"])
        self.assertEqual(ordre_fitxer("/v/03_foto.jpg", "aid=no")[-1], OPCIONS_FOTO + ",aid=no")

    def test_arguments_audio(self):
        args = arguments_audio("/run/ardmx-media/so-a.sock")
        self.assertIn("--no-video", args)
        self.assertIn("--load-scripts=no", args)
        self.assertIn("--audio-device=alsa/ardmx_dac", args)
        self.assertIn("--keep-open=yes", args)
        self.assertIn("--input-ipc-server=/run/ardmx-media/so-a.sock", args)
        self.assertFalse(any(a.startswith("--vo=") or "drm" in a for a in args))
        efectes = arguments_audio("/run/ardmx-media/efectes.sock", "hdmi", keep_open=False)
        self.assertIn("--keep-open=no", efectes)
        self.assertIn("--audio-device=alsa/default:CARD=vc4hdmi", efectes)

    def enregistra(self, objecte):
        ordres = []
        objecte.ordre = lambda *a: ordres.append(list(a))
        return ordres

    def test_imatge_de_l_efecte_sense_so(self):
        pantalla = Pantalla()
        ordres = self.enregistra(pantalla)
        pantalla.carregar_efecte("/e/03_llamp.mp4", bucle=False, inici=1.5)
        self.assertEqual(ordres[-1], ["loadfile", "/e/03_llamp.mp4", "replace", -1, "aid=no,start=1.50"])
        pantalla.carregar_efecte("/e/03_llamp.mp4", bucle=True)
        self.assertEqual(ordres[-1], ["loadfile", "/e/03_llamp.mp4", "replace", -1, "aid=no"])
        self.assertIn(["set_property", "loop-file", "inf"], ordres)

    def test_reproductor_audio(self):
        rep = ReproductorAudio("/tmp/x.sock")
        ordres = self.enregistra(rep)
        rep.carregar("/a/01.mp3", bucle=True, pausa=False)
        self.assertEqual(ordres[-1], ["loadfile", "/a/01.mp3", "replace"])
        rep.mostrar_negra()
        rep.mostrar_carta()
        self.assertEqual(ordres[-2:], [["stop"], ["stop"]])
        rep.posar_volum(0.5)
        self.assertEqual(ordres[-1], ["set_property", "volume", 50.0])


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


MPV_FALS = """
import socket, sys, time
time.sleep(float(sys.argv[2]))
servidor = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
servidor.bind(sys.argv[1])
servidor.listen(1)
connexio, _ = servidor.accept()
time.sleep(30)
"""


@unittest.skipUnless(hasattr(__import__("socket"), "AF_UNIX") and os.name != "nt", "cal un sòcol Unix")
class ProvesSocolLent(unittest.TestCase):
    """L'mpv pot trigar uns segons a crear el sòcol amb poca memòria (22/12/2026)."""

    def engega(self, retard, temps_socol, avis):
        import tempfile
        from ardmx_media import reproductor
        carpeta = tempfile.mkdtemp()
        ruta = os.path.join(carpeta, "mpv.sock")
        client = reproductor.ClientMpv(ruta)
        abans = (reproductor.TEMPS_SOCOL, reproductor.AVIS_SOCOL)
        reproductor.TEMPS_SOCOL, reproductor.AVIS_SOCOL = temps_socol, avis
        self.addCleanup(setattr, reproductor, "TEMPS_SOCOL", abans[0])
        self.addCleanup(setattr, reproductor, "AVIS_SOCOL", abans[1])
        try:
            client._engegar_proces([sys.executable, "-c", MPV_FALS, ruta, str(retard)])
        finally:
            self.addCleanup(lambda: client.proc and client.proc.kill())
        return client

    def test_espera_un_mpv_lent_i_ho_anota(self):
        with self.assertLogs(level="WARNING") as registre:
            client = self.engega(retard=1.0, temps_socol=5.0, avis=0.5)
        self.assertTrue(client.viu())
        self.assertIn("ha trigat", registre.output[0])

    def test_un_mpv_que_no_crea_el_socol_falla(self):
        with self.assertRaisesRegex(RuntimeError, "no ha creat el sòcol"):
            self.engega(retard=5.0, temps_socol=0.5, avis=0.2)

    def test_un_mpv_que_surt_es_detecta_de_seguida(self):
        import time
        from ardmx_media import reproductor
        client = reproductor.ClientMpv("/tmp/no-hi-sera.sock")
        inici = time.monotonic()
        with self.assertRaisesRegex(RuntimeError, "ha sortit"):
            client._engegar_proces([sys.executable, "-c", "raise SystemExit(3)"])
        self.assertLess(time.monotonic() - inici, 3)


class ProvesPrimeraImatge(unittest.TestCase):
    """La pantalla sap quan el fitxer carregat ja mostra la primera imatge."""

    def setUp(self):
        from ardmx_media.reproductor import Pantalla
        self.pantalla = Pantalla(ruta_socl="/inexistent/mpv.sock")
        self.ordres = []
        self.pantalla.ordre = lambda *args: self.ordres.append(args)

    def esdeveniments(self, *noms):
        dades = b"".join(b'{"event":"' + nom.encode() + b'"}\n' for nom in noms)
        return self.pantalla._processa(dades)

    def test_espera_fitxer_i_primera_imatge(self):
        p = self.pantalla
        p.mostrar_fitxer("/srv/ardmx-media/visual/01_a.mp4")
        self.assertEqual(p.fase, "esperant_fitxer")
        self.esdeveniments("playback-restart")      # del fitxer anterior (volta de bucle)
        self.assertEqual(p.fase, "esperant_fitxer")
        self.esdeveniments("file-loaded")
        self.assertEqual(p.fase, "esperant_imatge")
        self.esdeveniments("playback-restart")
        self.assertEqual(p.fase, "llesta")

    def test_linies_partides_i_respostes(self):
        p = self.pantalla
        p.mostrar_negra()
        self.assertEqual(p._processa(b'{"event":"file-lo'), [])
        respostes = p._processa(b'aded"}\n{"request_id":3,"data":1,"error":"success"}\n')
        self.assertEqual(respostes, [{"request_id": 3, "data": 1, "error": "success"}])
        self.assertEqual(p.fase, "esperant_imatge")

    def test_activa_nomes_els_esdeveniments_necessaris(self):
        self.pantalla._despres_de_connectar()
        self.assertEqual(self.ordres, [("enable_event", "file-loaded"),
                                       ("enable_event", "playback-restart")])
