#!/usr/bin/env python3
"""Genera la carta d'ajust fixa de l'ARDMX Media."""

from PIL import Image, ImageDraw, ImageFont

AMPLADA = 1920
ALCADA = 1080


def generar_carta(ruta_logo="logo.png", sortida="carta.png"):
    imatge = Image.new("RGB", (AMPLADA, ALCADA), (18, 24, 34))
    logo = Image.open(ruta_logo).convert("RGBA")

    max_amplada = 1050
    max_alcada = 650
    proporcio = min(max_amplada / logo.width, max_alcada / logo.height)
    mida = (round(logo.width * proporcio), round(logo.height * proporcio))
    logo = logo.resize(mida, Image.Resampling.LANCZOS)

    dibuix = ImageDraw.Draw(imatge)
    centre_x = (AMPLADA - mida[0]) // 2
    centre_y = 270 - mida[1] // 2
    imatge.paste(logo, (centre_x, centre_y), logo)

    try:
        lletra = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 76
        )
    except OSError:
        lletra = ImageFont.load_default()

    text = "ARDMX Media"
    caixa = dibuix.textbbox((0, 0), text, font=lletra)
    text_amplada = caixa[2] - caixa[0]
    dibuix.text(
        ((AMPLADA - text_amplada) // 2, 770),
        text,
        fill=(255, 255, 255),
        font=lletra,
    )

    imatge.save(sortida, format="PNG")


if __name__ == "__main__":
    generar_carta()
