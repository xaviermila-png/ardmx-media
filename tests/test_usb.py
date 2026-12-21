import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media import usb
from ardmx_media.usb import ErrorUsb, executa_pla, mateix_contingut, planifica, troba_llapis


def escriu(ruta, contingut):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as fitxer:
        fitxer.write(contingut)


def llegeix(ruta):
    with open(ruta, "rb") as fitxer:
        return fitxer.read()


class ProvesCopia(unittest.TestCase):
    def setUp(self):
        self._usb = tempfile.TemporaryDirectory()
        self._pi = tempfile.TemporaryDirectory()
        self.usb, self.pi = self._usb.name, self._pi.name
        for carpeta in ("visual", "audio", "efectes"):
            os.makedirs(os.path.join(self.pi, carpeta))

    def tearDown(self):
        self._usb.cleanup()
        self._pi.cleanup()

    def pi_ls(self, carpeta):
        return sorted(os.listdir(os.path.join(self.pi, carpeta)))

    def copia(self, **opcions):
        files, canviades, error = executa_pla(self.usb, self.pi, **opcions)
        return {f"{f['carpeta']}/{f['nom']}": f for f in files}, canviades, error

    def pla(self):
        return {f"{f['carpeta']}/{f['nom']}": f["resultat"] for f in planifica(self.usb, self.pi)}

    # --- Regles de comparació ---------------------------------------------
    def test_fitxer_nou(self):
        escriu(os.path.join(self.usb, "audio", "01_grills.wav"), b"grills")
        files, canviades, error = self.copia()
        self.assertIsNone(error)
        self.assertEqual(files["audio/01_grills.wav"]["resultat"], "nou")
        self.assertEqual(llegeix(os.path.join(self.pi, "audio", "01_grills.wav")), b"grills")
        self.assertEqual(canviades, [os.path.join(self.pi, "audio", "01_grills.wav")])

    def test_mateix_nom_mateixa_mida_contingut_diferent_substitueix(self):
        # Un WAV tornat a editar amb la mateixa durada: mateixa mida, contingut diferent.
        escriu(os.path.join(self.pi, "audio", "02_ocells.wav"), b"RIFF-versio-A-0000")
        escriu(os.path.join(self.usb, "audio", "02_ocells.wav"), b"RIFF-versio-B-1111")
        self.assertEqual(os.path.getsize(os.path.join(self.pi, "audio", "02_ocells.wav")),
                         os.path.getsize(os.path.join(self.usb, "audio", "02_ocells.wav")))
        files, canviades, _ = self.copia()
        fila = files["audio/02_ocells.wav"]
        self.assertEqual(fila["resultat"], "substitueix")
        self.assertIn("contingut diferent", fila["detall"])
        self.assertEqual(llegeix(os.path.join(self.pi, "audio", "02_ocells.wav")), b"RIFF-versio-B-1111")
        self.assertEqual(len(canviades), 1)

    def test_mateix_nom_i_contingut_identic_es_salta(self):
        escriu(os.path.join(self.pi, "efectes", "01_bip.wav"), b"bip")
        escriu(os.path.join(self.usb, "efectes", "01_bip.wav"), b"bip")
        abans = os.stat(os.path.join(self.pi, "efectes", "01_bip.wav")).st_ino
        files, canviades, _ = self.copia()
        self.assertEqual(files["efectes/01_bip.wav"]["resultat"], "idèntic")
        self.assertEqual(canviades, [])
        self.assertEqual(os.stat(os.path.join(self.pi, "efectes", "01_bip.wav")).st_ino, abans)

    def test_mateix_nom_mida_diferent_substitueix(self):
        escriu(os.path.join(self.pi, "visual", "03_estrella.png"), b"curt")
        escriu(os.path.join(self.usb, "visual", "03_estrella.png"), b"molt mes llarg")
        files, _, _ = self.copia()
        self.assertEqual(files["visual/03_estrella.png"]["resultat"], "substitueix")
        self.assertIn("mida diferent", files["visual/03_estrella.png"]["detall"])

    def test_mateix_numero_nom_diferent_substitueix_i_esborra_el_vell(self):
        escriu(os.path.join(self.pi, "visual", "03_estrella.jpg"), b"vell")
        escriu(os.path.join(self.usb, "visual", "03_estel_nou.png"), b"nou")
        files, _, _ = self.copia()
        self.assertEqual(files["visual/03_estel_nou.png"]["resultat"], "substitueix")
        self.assertIn("03_estrella.jpg", files["visual/03_estel_nou.png"]["detall"])
        self.assertEqual(files["visual/03_estrella.jpg"]["resultat"], "esborra")
        self.assertEqual(self.pi_ls("visual"), ["03_estel_nou.png"])

    def test_ignorats(self):
        escriu(os.path.join(self.usb, "visual", "sense_numero.mp4"), b"x")
        escriu(os.path.join(self.usb, "visual", "04_text.txt"), b"x")
        escriu(os.path.join(self.usb, "visual", "300_fora.mp4"), b"x")
        escriu(os.path.join(self.usb, "visual", "05_a.mp4"), b"a")
        escriu(os.path.join(self.usb, "visual", "05_b.mp4"), b"b")
        escriu(os.path.join(self.usb, "visual", "._05_a.mp4"), b"macos")
        escriu(os.path.join(self.usb, "altres", "01_x.mp4"), b"x")
        files, _, _ = self.copia()
        for nom in ("sense_numero.mp4", "04_text.txt", "300_fora.mp4", "05_b.mp4"):
            self.assertEqual(files["visual/" + nom]["resultat"], "ignorat", nom)
        self.assertNotIn("visual/._05_a.mp4", files)
        self.assertEqual(self.pi_ls("visual"), ["05_a.mp4"])

    # --- Pla: no toca res ---------------------------------------------------
    def test_el_pla_no_toca_res(self):
        escriu(os.path.join(self.pi, "audio", "01_vell.mp3"), b"vell")
        escriu(os.path.join(self.pi, "audio", "02_igual.mp3"), b"igual")
        escriu(os.path.join(self.pi, "audio", "09_sobrant.mp3"), b"sobra")
        escriu(os.path.join(self.usb, "audio", "01_nou_nom.mp3"), b"nou")
        escriu(os.path.join(self.usb, "audio", "02_igual.mp3"), b"igual")
        escriu(os.path.join(self.usb, "audio", "03_nou.mp3"), b"3")
        self.assertEqual(self.pla(), {
            "audio/01_nou_nom.mp3": "substitueix", "audio/02_igual.mp3": "idèntic",
            "audio/03_nou.mp3": "nou", "audio/01_vell.mp3": "esborra",
            "audio/09_sobrant.mp3": "esborra"})
        self.assertEqual(self.pi_ls("audio"), ["01_vell.mp3", "02_igual.mp3", "09_sobrant.mp3"])

    # --- Mirall: les quatre proves de l'usuari --------------------------------
    def test_llapis_amb_menys_fitxers_esborra_els_sobrants(self):
        for nom in ("01_a.mp4", "02_b.jpg", "03_c.png"):
            escriu(os.path.join(self.pi, "visual", nom), nom.encode())
        escriu(os.path.join(self.pi, "visual", "notes.txt"), b"x")
        escriu(os.path.join(self.usb, "visual", "02_b.jpg"), b"02_b.jpg")
        files, canviades, error = self.copia()
        self.assertIsNone(error)
        self.assertEqual(self.pi_ls("visual"), ["02_b.jpg"])
        for nom in ("01_a.mp4", "03_c.png", "notes.txt"):
            self.assertEqual(files["visual/" + nom]["resultat"], "esborra")
        self.assertEqual(len(canviades), 3)

    def test_llapis_sense_carpeta_efectes_no_toca_els_efectes(self):
        escriu(os.path.join(self.pi, "efectes", "01_tro.mp3"), b"tro")
        escriu(os.path.join(self.pi, "audio", "01_vell.mp3"), b"vell")
        escriu(os.path.join(self.usb, "audio", "02_nou.mp3"), b"nou")
        files, _, error = self.copia()
        self.assertIsNone(error)
        self.assertEqual(self.pi_ls("efectes"), ["01_tro.mp3"])
        self.assertEqual(self.pi_ls("audio"), ["02_nou.mp3"])
        self.assertFalse(any(clau.startswith("efectes/") for clau in files))

    def test_llapis_sense_cap_carpeta_no_fa_res(self):
        escriu(os.path.join(self.pi, "visual", "01_a.mp4"), b"a")
        escriu(os.path.join(self.usb, "01_solt.mp4"), b"x")
        with self.assertRaises(ErrorUsb):
            planifica(self.usb, self.pi)
        with self.assertRaises(ErrorUsb):
            executa_pla(self.usb, self.pi)
        self.assertEqual(self.pi_ls("visual"), ["01_a.mp4"])

    def test_treure_el_llapis_a_mitja_copia_no_esborra_res(self):
        escriu(os.path.join(self.pi, "audio", "09_sobrant.mp3"), b"sobra")
        escriu(os.path.join(self.pi, "visual", "05_sobrant.mp4"), b"sobra")
        escriu(os.path.join(self.usb, "audio", "01_a.mp3"), b"a")
        escriu(os.path.join(self.usb, "audio", "02_b.mp3"), b"b")
        escriu(os.path.join(self.usb, "visual", "01_c.mp4"), b"c")
        copiats = []

        def copia_que_falla(origen, desti):
            if copiats:   # el segon fitxer: s'ha tret el llapis
                raise OSError(5, "Input/output error")
            usb._copia_segura(origen, desti)
            copiats.append(desti)

        files, _, error = self.copia(copia=copia_que_falla)
        self.assertIn("no s'ha esborrat cap fitxer", error)
        # Ordre de la còpia: visual, audio, efectes. El vídeo s'ha copiat; l'àudio 1 no.
        self.assertEqual(self.pi_ls("visual"), ["01_c.mp4", "05_sobrant.mp4"])
        self.assertEqual(self.pi_ls("audio"), ["09_sobrant.mp3"])
        self.assertNotIn("esborra", [f["resultat"] for f in files.values()])
        self.assertIn("error", [f["resultat"] for f in files.values()])

    def test_llapis_illegible_abans_d_esborrar_no_esborra_res(self):
        escriu(os.path.join(self.pi, "audio", "09_sobrant.mp3"), b"sobra")
        escriu(os.path.join(self.usb, "audio", "01_a.mp3"), b"a")

        def copia_i_treu(origen, desti):
            usb._copia_segura(origen, desti)
            shutil.rmtree(os.path.join(self.usb, "audio"))   # el llapis desapareix

        _, _, error = self.copia(copia=copia_i_treu)
        self.assertIn("no s'ha esborrat cap fitxer", error)
        self.assertIn("09_sobrant.mp3", self.pi_ls("audio"))

    def test_sense_espai_no_copia_ni_esborra(self):
        escriu(os.path.join(self.pi, "visual", "09_sobrant.mp4"), b"sobra")
        escriu(os.path.join(self.usb, "visual", "01_gran.mp4"), b"x" * 100)
        files, canviades, error = self.copia(espai=lambda carpeta: 10)
        self.assertIn("espai", error)
        self.assertEqual(canviades, [])
        self.assertEqual(self.pi_ls("visual"), ["09_sobrant.mp4"])

    def test_esborra_copies_tallades(self):
        escriu(os.path.join(self.pi, "audio", ".01_grills.wav" + usb.SUFIX_TEMPORAL), b"mig")
        escriu(os.path.join(self.usb, "audio", "01_grills.wav"), b"sencer")
        self.copia()
        self.assertEqual(self.pi_ls("audio"), ["01_grills.wav"])

    def test_informa_de_cada_fitxer(self):
        escriu(os.path.join(self.usb, "audio", "01_a.mp3"), b"a")
        escriu(os.path.join(self.usb, "efectes", "01_b.wav"), b"b")
        vistes = []
        executa_pla(self.usb, self.pi, informa=vistes.append)
        self.assertEqual([f["nom"] for f in vistes], ["01_a.mp3", "01_b.wav"])


class ProvesComparacio(unittest.TestCase):
    def test_mateix_contingut(self):
        with tempfile.TemporaryDirectory() as carpeta:
            a, b, c = (os.path.join(carpeta, n) for n in "abc")
            escriu(a, b"1234" * 1000)
            escriu(b, b"1234" * 1000)
            escriu(c, b"1234" * 999 + b"1235")
            self.assertTrue(mateix_contingut(a, b))
            self.assertFalse(mateix_contingut(a, c))


class ProvesLlapis(unittest.TestCase):
    def executa(self, dispositius):
        sortida = json.dumps({"blockdevices": dispositius})
        return lambda *a, **k: SimpleNamespace(stdout=sortida, returncode=0, stderr="")

    def test_troba_la_particio_usb(self):
        dispositius = [
            {"name": "mmcblk0", "path": "/dev/mmcblk0", "type": "disk", "tran": "mmc",
             "children": [{"path": "/dev/mmcblk0p3", "type": "part", "fstype": "ext4"}]},
            {"name": "sda", "path": "/dev/sda", "type": "disk", "tran": "usb", "fstype": None,
             "children": [{"path": "/dev/sda1", "type": "part", "fstype": "vfat",
                           "label": "DISC USB"}]},
        ]
        self.assertEqual(troba_llapis(self.executa(dispositius)), ("/dev/sda1", "vfat", "DISC USB"))

    def test_sense_llapis(self):
        dispositius = [{"name": "mmcblk0", "path": "/dev/mmcblk0", "type": "disk", "tran": "mmc"}]
        with self.assertRaises(ErrorUsb):
            troba_llapis(self.executa(dispositius))


if __name__ == "__main__":
    unittest.main()
