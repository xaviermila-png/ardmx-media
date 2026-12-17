#!/usr/bin/env python3
"""Genera la carta d'ajust fixa de l'ARDMX Media (carta.png, 1920x1080)."""

import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont

AMPLADA = 1920
ALCADA = 1080
FONS = (18, 24, 34)
MARGE = 0.10  # zona segura: el 10 % de cada vora queda buit (pantalles que retallen)

FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def lletra(mida):
    for ruta in FONTS:
        try:
            return ImageFont.truetype(ruta, mida)
        except OSError:
            continue
    sys.exit("No he trobat cap font TrueType: instal·la fonts-dejavu-core")


def arrodonir_cantonades(logo, radi):
    """Fa transparents les cantonades del logo (el PNG original hi té blanc)."""
    marge = max(2, logo.width // 150)  # retalla també la vora blanca antialiasada
    mascara = Image.new("L", logo.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle(
        (marge, marge, logo.width - 1 - marge, logo.height - 1 - marge), radius=radi, fill=255
    )
    logo.putalpha(ImageChops.multiply(logo.getchannel("A"), mascara))
    return logo


def generar_carta(ruta_logo="logo.png", sortida="carta.png"):
    imatge = Image.new("RGB", (AMPLADA, ALCADA), FONS)
    dibuix = ImageDraw.Draw(imatge)

    # Zona segura
    x0, y0 = int(AMPLADA * MARGE), int(ALCADA * MARGE)
    alt_util = ALCADA - 2 * y0

    font = lletra(84)
    text = "ARDMX Media"
    caixa = dibuix.textbbox((0, 0), text, font=font)
    text_amplada, text_alcada = caixa[2] - caixa[0], caixa[3] - caixa[1]
    separacio = 50

    # Logo: tan gran com càpiga a la zona segura deixant lloc al text
    logo = Image.open(ruta_logo).convert("RGBA")
    costat = alt_util - text_alcada - separacio
    logo = logo.resize((costat, costat), Image.Resampling.LANCZOS)
    logo = arrodonir_cantonades(logo, radi=int(costat * 0.20))

    bloc = costat + separacio + text_alcada
    y_logo = y0 + (alt_util - bloc) // 2
    imatge.paste(logo, ((AMPLADA - costat) // 2, y_logo), logo)

    y_text = y_logo + costat + separacio - caixa[1]
    dibuix.text(((AMPLADA - text_amplada) // 2, y_text), text, fill=(255, 255, 255), font=font)

    imatge.save(sortida, format="PNG")


if __name__ == "__main__":
    generar_carta(*sys.argv[1:3])
