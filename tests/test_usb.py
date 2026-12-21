import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media import usb
from ardmx_media.usb import (ErrorUsb, executa_pla, mateix_contingut, pla_carrega, pla_desa,
                             troba_llapis)


def escriu(ruta, contingut):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as fitxer:
        fitxer.write(contingut)


def llegeix(ruta):
    with open(ruta, "rb") as fitxer:
        return fitxer.read()


class Base(unittest.TestCase):
    def setUp(self):
        self._usb = tempfile.TemporaryDirectory()
        self._pi = tempfile.TemporaryDirectory()
        self.usb, self.pi = self._usb.name, self._pi.name
        self.llapis = os.path.join(self.usb, "ardmx-media")   # on van els continguts
        for carpeta in ("visual", "audio", "efectes"):
            os.makedirs(os.path.join(self.pi, carpeta))

    def tearDown(self):
        self._usb.cleanup()
        self._pi.cleanup()

    @staticmethod
    def ls(*parts):
        return sorted(os.listdir(os.path.join(*parts)))

    def pi_ls(self, carpeta):
        return self.ls(self.pi, carpeta)


class ProvesCarrega(Base):
    """Càrrega: de ardmx-media/ del llapis a la Pi."""

    def copia(self, **opcions):
        pla = pla_carrega(self.usb, self.pi)
        files, canviades, error = executa_pla(pla, self.llapis, self.pi, **opcions)
        return {f"{f['carpeta']}/{f['nom']}": f for f in files}, canviades, error

    def pla(self):
        return {f"{f['carpeta']}/{f['nom']}": f["resultat"] for f in pla_carrega(self.usb, self.pi)}

    # --- On són les carpetes ------------------------------------------------
    def test_sense_ardmx_media_no_fa_res(self):
        escriu(os.path.join(self.usb, "altres", "01_x.mp4"), b"x")
        with self.assertRaisesRegex(ErrorUsb, "no té la carpeta ardmx-media"):
            pla_carrega(self.usb, self.pi)

    def test_carpetes_a_l_arrel_avisa_i_no_copia(self):
        escriu(os.path.join(self.usb, "visual", "01_x.mp4"), b"x")
        with self.assertRaisesRegex(ErrorUsb, "mou-les dins ardmx-media"):
            pla_carrega(self.usb, self.pi)
        os.makedirs(self.llapis)   # ardmx-media/ buida i les carpetes a l'arrel
        with self.assertRaisesRegex(ErrorUsb, "mou-les dins ardmx-media"):
            pla_carrega(self.usb, self.pi)
        self.assertEqual(self.pi_ls("visual"), [])

    def test_ardmx_media_sense_carpetes_no_fa_res(self):
        escriu(os.path.join(self.llapis, "LLEGEIX-ARDMX.txt"), b"x")
        with self.assertRaisesRegex(ErrorUsb, "no té cap carpeta"):
            pla_carrega(self.usb, self.pi)

    def test_res_de_fora_d_ardmx_media(self):
        escriu(os.path.join(self.usb, "visual", "07_arrel.mp4"), b"arrel")
        escriu(os.path.join(self.llapis, "visual", "01_bo.mp4"), b"bo")
        self.copia()
        self.assertEqual(self.pi_ls("visual"), ["01_bo.mp4"])

    # --- Regles de comparació ---------------------------------------------
    def test_fitxer_nou(self):
        escriu(os.path.join(self.llapis, "audio", "01_grills.wav"), b"grills")
        files, canviades, error = self.copia()
        self.assertIsNone(error)
        self.assertEqual(files["audio/01_grills.wav"]["resultat"], "nou")
        self.assertEqual(llegeix(os.path.join(self.pi, "audio", "01_grills.wav")), b"grills")
        self.assertEqual(canviades, [os.path.join(self.pi, "audio", "01_grills.wav")])

    def test_mateix_nom_mateixa_mida_contingut_diferent_substitueix(self):
        # Un WAV tornat a editar amb la mateixa durada: mateixa mida, contingut diferent.
        escriu(os.path.join(self.pi, "audio", "02_ocells.wav"), b"RIFF-versio-A-0000")
        escriu(os.path.join(self.llapis, "audio", "02_ocells.wav"), b"RIFF-versio-B-1111")
        files, canviades, _ = self.copia()
        fila = files["audio/02_ocells.wav"]
        self.assertEqual(fila["resultat"], "substitueix")
        self.assertIn("contingut diferent", fila["detall"])
        self.assertEqual(llegeix(os.path.join(self.pi, "audio", "02_ocells.wav")), b"RIFF-versio-B-1111")
        self.assertEqual(len(canviades), 1)

    def test_mateix_nom_i_contingut_identic_es_salta(self):
        escriu(os.path.join(self.pi, "efectes", "01_bip.wav"), b"bip")
        escriu(os.path.join(self.llapis, "efectes", "01_bip.wav"), b"bip")
        abans = os.stat(os.path.join(self.pi, "efectes", "01_bip.wav")).st_ino
        files, canviades, _ = self.copia()
        self.assertEqual(files["efectes/01_bip.wav"]["resultat"], "idèntic")
        self.assertEqual(canviades, [])
        self.assertEqual(os.stat(os.path.join(self.pi, "efectes", "01_bip.wav")).st_ino, abans)

    def test_mateix_nom_mida_diferent_substitueix(self):
        escriu(os.path.join(self.pi, "visual", "03_estrella.png"), b"curt")
        escriu(os.path.join(self.llapis, "visual", "03_estrella.png"), b"molt mes llarg")
        files, _, _ = self.copia()
        self.assertEqual(files["visual/03_estrella.png"]["resultat"], "substitueix")
        self.assertIn("mida diferent", files["visual/03_estrella.png"]["detall"])

    def test_mateix_numero_nom_diferent_substitueix_i_esborra_el_vell(self):
        escriu(os.path.join(self.pi, "visual", "03_estrella.jpg"), b"vell")
        escriu(os.path.join(self.llapis, "visual", "03_estel_nou.png"), b"nou")
        files, _, _ = self.copia()
        self.assertEqual(files["visual/03_estel_nou.png"]["resultat"], "substitueix")
        self.assertIn("03_estrella.jpg", files["visual/03_estel_nou.png"]["detall"])
        self.assertEqual(files["visual/03_estrella.jpg"]["resultat"], "esborra")
        self.assertEqual(self.pi_ls("visual"), ["03_estel_nou.png"])

    def test_ignorats(self):
        for nom in ("sense_numero.mp4", "04_text.txt", "300_fora.mp4", "05_a.mp4", "05_b.mp4",
                    "._05_a.mp4"):
            escriu(os.path.join(self.llapis, "visual", nom), nom.encode())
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
        escriu(os.path.join(self.llapis, "audio", "01_nou_nom.mp3"), b"nou")
        escriu(os.path.join(self.llapis, "audio", "02_igual.mp3"), b"igual")
        escriu(os.path.join(self.llapis, "audio", "03_nou.mp3"), b"3")
        self.assertEqual(self.pla(), {
            "audio/01_nou_nom.mp3": "substitueix", "audio/02_igual.mp3": "idèntic",
            "audio/03_nou.mp3": "nou", "audio/01_vell.mp3": "esborra",
            "audio/09_sobrant.mp3": "esborra"})
        self.assertEqual(self.pi_ls("audio"), ["01_vell.mp3", "02_igual.mp3", "09_sobrant.mp3"])

    # --- Mirall ---------------------------------------------------------------
    def test_llapis_amb_menys_fitxers_esborra_els_sobrants(self):
        for nom in ("01_a.mp4", "02_b.jpg", "03_c.png", "notes.txt"):
            escriu(os.path.join(self.pi, "visual", nom), nom.encode())
        escriu(os.path.join(self.llapis, "visual", "02_b.jpg"), b"02_b.jpg")
        files, canviades, error = self.copia()
        self.assertIsNone(error)
        self.assertEqual(self.pi_ls("visual"), ["02_b.jpg"])
        for nom in ("01_a.mp4", "03_c.png", "notes.txt"):
            self.assertEqual(files["visual/" + nom]["resultat"], "esborra")
        self.assertEqual(len(canviades), 3)

    def test_llapis_sense_carpeta_efectes_no_toca_els_efectes(self):
        escriu(os.path.join(self.pi, "efectes", "01_tro.mp3"), b"tro")
        escriu(os.path.join(self.pi, "audio", "01_vell.mp3"), b"vell")
        escriu(os.path.join(self.llapis, "audio", "02_nou.mp3"), b"nou")
        files, _, error = self.copia()
        self.assertIsNone(error)
        self.assertEqual(self.pi_ls("efectes"), ["01_tro.mp3"])
        self.assertEqual(self.pi_ls("audio"), ["02_nou.mp3"])
        self.assertFalse(any(clau.startswith("efectes/") for clau in files))

    def test_treure_el_llapis_a_mitja_copia_no_esborra_res(self):
        escriu(os.path.join(self.pi, "audio", "09_sobrant.mp3"), b"sobra")
        escriu(os.path.join(self.pi, "visual", "05_sobrant.mp4"), b"sobra")
        escriu(os.path.join(self.llapis, "audio", "01_a.mp3"), b"a")
        escriu(os.path.join(self.llapis, "audio", "02_b.mp3"), b"b")
        escriu(os.path.join(self.llapis, "visual", "01_c.mp4"), b"c")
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

    def test_llapis_illegible_abans_d_esborrar_no_esborra_res(self):
        escriu(os.path.join(self.pi, "audio", "09_sobrant.mp3"), b"sobra")
        escriu(os.path.join(self.llapis, "audio", "01_a.mp3"), b"a")

        def copia_i_treu(origen, desti):
            usb._copia_segura(origen, desti)
            shutil.rmtree(os.path.join(self.llapis, "audio"))   # el llapis desapareix

        _, _, error = self.copia(copia=copia_i_treu)
        self.assertIn("no s'ha esborrat cap fitxer", error)
        self.assertIn("09_sobrant.mp3", self.pi_ls("audio"))

    def test_sense_espai_no_copia_ni_esborra(self):
        escriu(os.path.join(self.pi, "visual", "09_sobrant.mp4"), b"sobra")
        escriu(os.path.join(self.llapis, "visual", "01_gran.mp4"), b"x" * 100)
        _, canviades, error = self.copia(espai=lambda carpeta: 10)
        self.assertIn("espai", error)
        self.assertEqual(canviades, [])
        self.assertEqual(self.pi_ls("visual"), ["09_sobrant.mp4"])

    def test_esborra_copies_tallades(self):
        escriu(os.path.join(self.pi, "audio", ".01_grills.wav" + usb.SUFIX_TEMPORAL), b"mig")
        escriu(os.path.join(self.llapis, "audio", "01_grills.wav"), b"sencer")
        self.copia()
        self.assertEqual(self.pi_ls("audio"), ["01_grills.wav"])


class ProvesDesa(Base):
    """Còpia de seguretat: de la Pi a ardmx-media/ del llapis."""

    def pla(self, sistema="vfat", espai=lambda carpeta: 10 ** 12):
        return pla_desa(self.pi, self.usb, sistema, espai=espai)

    def desa(self, sistema="vfat", **opcions):
        pla, problema = self.pla(sistema)
        self.assertIsNone(problema)
        files, canviades, error = executa_pla(pla, self.pi, self.llapis, marge=0,
                                              propietari=False, **opcions)
        return {f"{f['carpeta']}/{f['nom']}": f for f in files}, canviades, error

    def omple_pi(self):
        escriu(os.path.join(self.pi, "visual", "01_nit.mp4"), b"nit")
        escriu(os.path.join(self.pi, "audio", "01_grills.mp3"), b"grills")
        escriu(os.path.join(self.pi, "efectes", "02_tro.mp3"), b"tro")

    def test_llapis_buit_crea_ardmx_media_i_copia_tot(self):
        self.omple_pi()
        files, _, error = self.desa()
        self.assertIsNone(error)
        self.assertEqual({clau: f["resultat"] for clau, f in files.items()}, {
            "visual/01_nit.mp4": "nou", "audio/01_grills.mp3": "nou", "efectes/02_tro.mp3": "nou"})
        self.assertEqual(llegeix(os.path.join(self.llapis, "efectes", "02_tro.mp3")), b"tro")

    def test_el_pla_no_toca_res(self):
        self.omple_pi()
        escriu(os.path.join(self.llapis, "visual", "09_vell.mp4"), b"vell")
        pla, problema = self.pla()
        self.assertIsNone(problema)
        self.assertEqual({f"{f['carpeta']}/{f['nom']}": f["resultat"] for f in pla}, {
            "visual/01_nit.mp4": "nou", "visual/09_vell.mp4": "esborra",
            "audio/01_grills.mp3": "nou", "efectes/02_tro.mp3": "nou"})
        self.assertEqual(self.ls(self.llapis), ["visual"])
        self.assertEqual(self.ls(self.llapis, "visual"), ["09_vell.mp4"])

    def test_mirall_esborra_sobrants_i_no_toca_la_resta_del_llapis(self):
        self.omple_pi()
        escriu(os.path.join(self.llapis, "visual", "09_vell.mp4"), b"vell")
        escriu(os.path.join(self.llapis, "audio", "notes.txt"), b"notes")
        escriu(os.path.join(self.llapis, "LLEGEIX-ARDMX.txt"), b"llegeix")
        escriu(os.path.join(self.llapis, "altres", "x.mp4"), b"x")
        escriu(os.path.join(self.usb, "fotos", "vacances.jpg"), b"v")
        _, _, error = self.desa()
        self.assertIsNone(error)
        self.assertEqual(self.ls(self.llapis, "visual"), ["01_nit.mp4"])
        self.assertEqual(self.ls(self.llapis, "audio"), ["01_grills.mp3"])
        self.assertEqual(llegeix(os.path.join(self.llapis, "LLEGEIX-ARDMX.txt")), b"llegeix")
        self.assertEqual(self.ls(self.llapis, "altres"), ["x.mp4"])
        self.assertEqual(self.ls(self.usb, "fotos"), ["vacances.jpg"])

    def test_desa_tots_els_fitxers_de_la_pi(self):
        # Al llapis queda exactament el que té la Pi, encara que no estigui numerat.
        escriu(os.path.join(self.pi, "visual", "sense_numero.png"), b"x")
        files, _, _ = self.desa()
        self.assertEqual(files["visual/sense_numero.png"]["resultat"], "nou")

    def test_identic_i_contingut_diferent(self):
        escriu(os.path.join(self.pi, "audio", "01_a.wav"), b"AAAA")
        escriu(os.path.join(self.pi, "audio", "02_b.wav"), b"BBBB")
        escriu(os.path.join(self.llapis, "audio", "01_a.wav"), b"AAAA")
        escriu(os.path.join(self.llapis, "audio", "02_b.wav"), b"bbbb")
        files, _, _ = self.desa()
        self.assertEqual(files["audio/01_a.wav"]["resultat"], "idèntic")
        self.assertEqual(files["audio/02_b.wav"]["resultat"], "substitueix")
        self.assertEqual(llegeix(os.path.join(self.llapis, "audio", "02_b.wav")), b"BBBB")

    def test_treure_el_llapis_a_mitja_copia_no_esborra_res(self):
        self.omple_pi()
        escriu(os.path.join(self.llapis, "visual", "09_vell.mp4"), b"vell")
        copiats = []

        def copia_que_falla(origen, desti):
            if copiats:
                raise OSError(5, "Input/output error")
            usb._copia_segura(origen, desti, propietari=False)
            copiats.append(desti)

        files, _, error = self.desa(copia=copia_que_falla)
        self.assertIn("no s'ha esborrat cap fitxer", error)
        self.assertIn("09_vell.mp4", self.ls(self.llapis, "visual"))
        self.assertNotIn("esborra", [f["resultat"] for f in files.values()])

    def test_sense_espai_al_llapis_no_comenca(self):
        self.omple_pi()
        pla, problema = self.pla(espai=lambda carpeta: 5)
        self.assertIn("no hi ha prou espai al llapis", problema)

    def test_fitxer_de_mes_de_4_gb_en_fat32(self):
        escriu(os.path.join(self.pi, "visual", "01_llarg.mp4"), b"x" * 50)
        limit = usb.LIMIT_FAT32
        usb.LIMIT_FAT32 = 10       # per no haver de crear un fitxer de 4 GB
        try:
            pla, problema = self.pla("vfat")
            self.assertEqual(pla[0]["resultat"], "error")
            self.assertIn("4 GB", problema)
            pla, problema = self.pla("exfat")
            self.assertEqual(pla[0]["resultat"], "nou")
            self.assertIsNone(problema)
        finally:
            usb.LIMIT_FAT32 = limit

    def test_fat_no_distingeix_majuscules(self):
        escriu(os.path.join(self.pi, "visual", "01_Nit.mp4"), b"nit")
        escriu(os.path.join(self.llapis, "visual", "01_nit.mp4"), b"nit")
        pla, _ = self.pla("vfat")
        self.assertEqual([(f["nom"], f["resultat"]) for f in pla], [("01_Nit.mp4", "substitueix")])
        self.assertIn("majúscules", pla[0]["detall"])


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
