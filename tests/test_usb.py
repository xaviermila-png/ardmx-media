import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media import usb
from ardmx_media.usb import ErrorUsb, copia_continguts, mateix_contingut, troba_llapis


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

    def copia(self):
        files, canviades = copia_continguts(self.usb, self.pi)
        return {f"{f['carpeta']}/{f['nom']}": f for f in files}, canviades

    def test_fitxer_nou(self):
        escriu(os.path.join(self.usb, "audio", "01_grills.wav"), b"grills")
        files, canviades = self.copia()
        self.assertEqual(files["audio/01_grills.wav"]["resultat"], "nou")
        self.assertEqual(llegeix(os.path.join(self.pi, "audio", "01_grills.wav")), b"grills")
        self.assertEqual(canviades, [os.path.join(self.pi, "audio", "01_grills.wav")])

    def test_mateix_nom_mateixa_mida_contingut_diferent_substitueix(self):
        # Un WAV tornat a editar amb la mateixa durada: mateixa mida, contingut diferent.
        escriu(os.path.join(self.pi, "audio", "02_ocells.wav"), b"RIFF-versio-A-0000")
        escriu(os.path.join(self.usb, "audio", "02_ocells.wav"), b"RIFF-versio-B-1111")
        self.assertEqual(os.path.getsize(os.path.join(self.pi, "audio", "02_ocells.wav")),
                         os.path.getsize(os.path.join(self.usb, "audio", "02_ocells.wav")))
        files, canviades = self.copia()
        fila = files["audio/02_ocells.wav"]
        self.assertEqual(fila["resultat"], "substitueix")
        self.assertIn("contingut diferent", fila["detall"])
        self.assertEqual(llegeix(os.path.join(self.pi, "audio", "02_ocells.wav")), b"RIFF-versio-B-1111")
        self.assertEqual(len(canviades), 1)

    def test_mateix_nom_i_contingut_identic_es_salta(self):
        escriu(os.path.join(self.pi, "efectes", "01_bip.wav"), b"bip")
        escriu(os.path.join(self.usb, "efectes", "01_bip.wav"), b"bip")
        abans = os.stat(os.path.join(self.pi, "efectes", "01_bip.wav")).st_ino
        files, canviades = self.copia()
        self.assertEqual(files["efectes/01_bip.wav"]["resultat"], "idèntic")
        self.assertEqual(canviades, [])
        # No s'ha tornat a escriure: és el mateix fitxer.
        self.assertEqual(os.stat(os.path.join(self.pi, "efectes", "01_bip.wav")).st_ino, abans)

    def test_mateix_nom_mida_diferent_substitueix(self):
        escriu(os.path.join(self.pi, "visual", "03_estrella.png"), b"curt")
        escriu(os.path.join(self.usb, "visual", "03_estrella.png"), b"molt mes llarg")
        files, _ = self.copia()
        self.assertEqual(files["visual/03_estrella.png"]["resultat"], "substitueix")
        self.assertIn("mida diferent", files["visual/03_estrella.png"]["detall"])
        self.assertEqual(llegeix(os.path.join(self.pi, "visual", "03_estrella.png")), b"molt mes llarg")

    def test_mateix_numero_nom_diferent_substitueix_i_esborra_el_vell(self):
        escriu(os.path.join(self.pi, "visual", "03_estrella.jpg"), b"vell")
        escriu(os.path.join(self.usb, "visual", "03_estel_nou.png"), b"nou")
        files, _ = self.copia()
        fila = files["visual/03_estel_nou.png"]
        self.assertEqual(fila["resultat"], "substitueix")
        self.assertIn("03_estrella.jpg", fila["detall"])
        self.assertEqual(sorted(os.listdir(os.path.join(self.pi, "visual"))), ["03_estel_nou.png"])

    def test_fitxers_de_la_pi_que_no_son_al_llapis_es_queden(self):
        escriu(os.path.join(self.pi, "visual", "01_campanes.mp4"), b"v")
        escriu(os.path.join(self.usb, "visual", "02_pastors.mp4"), b"w")
        self.copia()
        self.assertEqual(sorted(os.listdir(os.path.join(self.pi, "visual"))),
                         ["01_campanes.mp4", "02_pastors.mp4"])

    def test_ignorats(self):
        escriu(os.path.join(self.usb, "visual", "sense_numero.mp4"), b"x")
        escriu(os.path.join(self.usb, "visual", "04_text.txt"), b"x")
        escriu(os.path.join(self.usb, "visual", "300_fora.mp4"), b"x")
        escriu(os.path.join(self.usb, "visual", "05_a.mp4"), b"a")
        escriu(os.path.join(self.usb, "visual", "05_b.mp4"), b"b")
        escriu(os.path.join(self.usb, "visual", "._05_a.mp4"), b"macos")
        escriu(os.path.join(self.usb, "altres", "01_x.mp4"), b"x")
        files, _ = self.copia()
        for nom in ("sense_numero.mp4", "04_text.txt", "300_fora.mp4", "05_b.mp4"):
            self.assertEqual(files["visual/" + nom]["resultat"], "ignorat", nom)
        self.assertEqual(files["visual/05_a.mp4"]["resultat"], "nou")
        self.assertNotIn("visual/._05_a.mp4", files)
        self.assertEqual(sorted(os.listdir(os.path.join(self.pi, "visual"))), ["05_a.mp4"])

    def test_sense_carpetes_al_llapis(self):
        escriu(os.path.join(self.usb, "01_solt.mp4"), b"x")
        with self.assertRaises(ErrorUsb):
            copia_continguts(self.usb, self.pi)

    def test_sense_espai_no_copia(self):
        escriu(os.path.join(self.usb, "visual", "01_gran.mp4"), b"x" * 100)
        files, canviades = copia_continguts(self.usb, self.pi, espai=lambda carpeta: 10)
        self.assertEqual(files[0]["resultat"], "error")
        self.assertEqual(canviades, [])
        self.assertEqual(os.listdir(os.path.join(self.pi, "visual")), [])

    def test_esborra_copies_tallades(self):
        escriu(os.path.join(self.pi, "audio", ".01_grills.wav" + usb.SUFIX_TEMPORAL), b"mig")
        escriu(os.path.join(self.usb, "audio", "01_grills.wav"), b"sencer")
        self.copia()
        self.assertEqual(sorted(os.listdir(os.path.join(self.pi, "audio"))), ["01_grills.wav"])

    def test_informa_de_cada_fitxer(self):
        escriu(os.path.join(self.usb, "audio", "01_a.mp3"), b"a")
        escriu(os.path.join(self.usb, "efectes", "01_b.wav"), b"b")
        vistes = []
        copia_continguts(self.usb, self.pi, informa=vistes.append)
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
