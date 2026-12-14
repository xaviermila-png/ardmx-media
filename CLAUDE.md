# ARDMX Video

Projecte per rebre DMX512 per UART i seleccionar/reproduir clips amb mpv en una Raspberry Pi Zero 2 W.

## Dispositiu

- SSH: `xavier@ardmxvideo.local` (autenticació SSH sense contrasenya).
- Directori de desplegament: `~/ardmx-video`.
- Sistema: Raspberry Pi OS / Debian; fitxer d'arrencada actiu: `/boot/firmware/config.txt`.
- Els scripts fan servir `/dev/serial0`; el port ha de ser la UART PL011 (`/dev/ttyAMA0`).
- `dmx_rx.py` rep DMX512 a 250000 baud, 8N2 i mostra els canals a partir de l'adreça base.
- `dmx_video.py` tria clips de vídeo ordenats alfabèticament segons el valor DMX del canal base. Els clips són a `~/videos` si no s'indica una altra carpeta.

## Desplegament i proves

- Després de qualsevol canvi, desplega `dmx_rx.py` i `dmx_video.py` a `~/ardmx-video` de la Pi amb `scp` o `rsync`.
- Prova sempre el codi desplegat per SSH a `xavier@ardmxvideo.local`; no donis una prova local per vàlida com a prova de la Pi.
- Comprovació de sintaxi: `ssh xavier@ardmxvideo.local 'python3 -m py_compile ~/ardmx-video/dmx_rx.py ~/ardmx-video/dmx_video.py'`.
- Prova del receptor: `ssh -t xavier@ardmxvideo.local 'python3 ~/ardmx-video/dmx_rx.py 1'`.
- Prova de vídeo: `ssh -t xavier@ardmxvideo.local 'python3 ~/ardmx-video/dmx_video.py ~/videos 1'`.
- La prova funcional requereix una font DMX connectada a la UART. La prova de vídeo també requereix clips compatibles a `~/videos` i una sessió gràfica activa per mostrar mpv.
