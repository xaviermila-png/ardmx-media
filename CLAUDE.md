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
- La prova funcional requereix una font DMX connectada a la UART i, en passos visuals, el projector per HDMI.

## Pantalla

- Sense Weston ni cap compositor: `ardmx-media.service` arrenca un sol `mpv --vo=gpu --gpu-context=drm --drm-connector=HDMI-A-1 --hwdec=no`, controlat per IPC a `/run/ardmx-media/mpv.sock`.
- La carta d'ajust és `/opt/ardmx-media/carta.png` (es genera al PC amb `generar_carta.py`). Només surt sense DMX; amb DMX la pantalla és negra.
- Només un procés pot tenir la pantalla DRM: abans de provar un `mpv` a mà, atura `ardmx-media.service`.
- `ardmx-weston.service` i `ardmx-video.service` queden instal·lats però desactivats.
- Per què `vo=gpu` i `hwdec=no`: a la Zero 2W, `--vo=drm` o `--hwdec=v4l2m2m-copy` perden la meitat de les imatges d'un vídeo 1080p30; `vo=gpu` amb descodificació per CPU el reprodueix sense pèrdues (~165 % CPU).
- Continguts: `/srv/ardmx-media/visual/` (`.mp4`, `.jpg`, `.png`), numerats pel prefix del nom. La llista es llegeix en arrencar el servei: després de copiar fitxers, `sudo systemctl restart ardmx-media`.

## Tornar al prototip antic (rollback)

```bash
sudo systemctl disable --now ardmx-media.service
sudo systemctl enable --now ardmx-weston.service ardmx-video.service
```

Per tornar a ARDMX Media: `sudo systemctl disable --now ardmx-weston.service ardmx-video.service && sudo systemctl enable --now ardmx-media.service`.

Per tornar a veure la consola a l'arrencada: `sudo cp -a /boot/firmware/cmdline.txt.ardmx-backup-before-tty3 /boot/firmware/cmdline.txt && sudo reboot` (consola a tty1 amb `quiet`) o `...backup-before-quiet` (sense `quiet`).

Per retirar el mode HDMI forçat: `sudo cp -a /boot/firmware/cmdline.txt.ardmx-carta-backup-before-hdmi /boot/firmware/cmdline.txt && sudo reboot`.
