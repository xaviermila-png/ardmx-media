import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "src"))

from ardmx_media.config import llegir_config, guardar_config


class ProvesConfiguracio(unittest.TestCase):
    def test_defectes_si_no_existeix(self):
        ruta = os.path.join(tempfile.gettempdir(), "ardmx-media-inexistent.ini")
        if os.path.exists(ruta):
            os.unlink(ruta)

        config = llegir_config(ruta)

        self.assertEqual(config.getint("dmx", "adreca"), 451)
        self.assertEqual(config.get("so", "sortida"), "i2s")

    def test_configuracio_valida(self):
        with tempfile.TemporaryDirectory() as directori:
            ruta = os.path.join(directori, "config.ini")
            with open(ruta, "w", encoding="utf-8") as fitxer:
                fitxer.write("[dmx]\nadreca = 487\n[so]\nsortida = i2s\n")

            config = llegir_config(ruta)

            self.assertEqual(config.getint("dmx", "adreca"), 487)
            self.assertEqual(config.get("so", "sortida"), "i2s")
            self.assertEqual(config.getint("pantalla", "carta_sense_dmx"), 5)

    def test_configuracio_invalida_fa_defectes(self):
        with tempfile.TemporaryDirectory() as directori:
            ruta = os.path.join(directori, "config.ini")
            with open(ruta, "w", encoding="utf-8") as fitxer:
                fitxer.write("[dmx]\nadreca = 999\n[so]\nsortida = usb\n")

            config = llegir_config(ruta)

            self.assertEqual(config.getint("dmx", "adreca"), 451)
            self.assertEqual(config.get("so", "sortida"), "i2s")

    def test_carta_sense_dmx_configurable(self):
        with tempfile.TemporaryDirectory() as directori:
            ruta = os.path.join(directori, "config.ini")
            with open(ruta, "w", encoding="utf-8") as fitxer:
                fitxer.write("[dmx]\nadreca = 487\n[so]\nsortida = i2s\n[pantalla]\ncarta_sense_dmx = 12\n")

            config = llegir_config(ruta)

            self.assertEqual(config.getint("pantalla", "carta_sense_dmx"), 12)

    def test_desament_atomic(self):
        with tempfile.TemporaryDirectory() as directori:
            ruta = os.path.join(directori, "config.ini")
            config = llegir_config(ruta)
            config.set("dmx", "adreca", "487")

            guardar_config(config, ruta)

            reregir = llegir_config(ruta)
            self.assertEqual(reregir.getint("dmx", "adreca"), 487)


if __name__ == "__main__":
    unittest.main()
