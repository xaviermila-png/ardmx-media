# ARDMX Media

Sistema per a Raspberry Pi Zero 2 W que rep DMX512 per UART i selecciona la reproducció d'àudio i/o vídeo amb `mpv`.

## Estat actual validat

- Recepció DMX512 a 250000 baud, 8N2 per `/dev/serial0`.
- UART PL011 a `/dev/ttyAMA0`.
- Canal base configurable: per defecte, canal 1.
- Càra dels vídeos per ordre alfabètic.
- Valor `0`: pantalla blava i sense vídeo.
- Valors `1..N`: reproducció del clip corresponent en bucle.
- Weston en mode kiosk sense barra ni menú.
- Sortida HDMI amb PipeWire i hardware decode V4L2 V4L2M2M.
- Serveis persistents `ardmx-weston.service` i `ardmx-video.service`.

## Components

- `dmx_rx.py`: receptor i descodificador DMX512.
- `dmx_diag.py`: diagnòstic de BREAK, bytes i trames.
- `dmx_video.py`: selecció i reproducció dels clips.
- `ardmx-weston.service`: compositor HDMI en mode kiosk.
- `ardmx-video.service`: seleccionador DMX i mpv com a servei.

## Execució

```bash
python3 ~/ardmx-video/dmx_diag.py
python3 ~/ardmx-video/dmx_rx.py 1
python3 ~/ardmx-video/dmx_video.py ~/videos 1
```

## Desplegament

L'equip de destinació és `xavier@ardmxvideo.local` i el directori instal·lat és `~/ardmx-video`.

```bash
scp dmx_rx.py dmx_diag.py dmx_video.py xavier@ardmxvideo.local:ardmx-video/
ssh xavier@ardmxvideo.local 'python3 -m py_compile ~/ardmx-video/dmx_rx.py ~/ardmx-video/dmx_diag.py ~/ardmx-video/dmx_video.py'
```

Cada canvi ha de validar-se sobre la Raspberry Pi per SSH.
