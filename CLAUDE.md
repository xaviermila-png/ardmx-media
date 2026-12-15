# ARDMX Media

Projecte per rebre DMX512 per UART i reproduir vídeo i so en una Raspberry Pi Zero 2 W.

## Dispositiu

- SSH: `xavier@ardmxvideo.local` (autenticació SSH sense contrasenya).
- Directori de desplegament: `~/ardmx-media` i instal·lació a `/opt/ardmx-media`.
- Sistema: Raspberry Pi OS / Debian; fitxer d'arrencada actiu: `/boot/firmware/config.txt`.
- Els scripts fan servir `/dev/serial0`; el port ha de ser la UART PL011 (`/dev/ttyAMA0`).
- `src/ardmx_media/dmx.py` rep DMX512 a 250000 baud, 8N2 i reutilitza `LectorDMX`.
- `src/ardmx_media/reproductor.py` controla la pantalla i, més endavant, vídeos i efectes.

## Desplegament i proves

- Després de qualsevol canvi, desplega el projecte a `~/ardmx-media` i executa `sudo ./install.sh`.
- Prova sempre el codi desplegat per SSH a `xavier@ardmxvideo.local`; no donis una prova local per vàlida com a prova de la Pi.
- Comprovació de sintaxi: `ssh xavier@ardmxvideo.local 'python3 -m py_compile /opt/ardmx-media/src/ardmx_media/*.py'`.
- Estat del servei: `ssh xavier@ardmxvideo.local 'sudo systemctl status ardmx-media.service --no-pager'`.
- Registre: `ssh xavier@ardmxvideo.local 'sudo journalctl -u ardmx-media.service -n 30'`.
- La prova funcional requereix una font DMX connectada a la UART i, en passos visuals, una sessió HDMI kiosk activa.
