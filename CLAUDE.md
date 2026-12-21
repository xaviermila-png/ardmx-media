# ARDMX Media

Projecte per rebre DMX512 per UART i reproduir vídeo i so en una Raspberry Pi Zero 2 W.

## Dispositiu

- SSH: `xavier@ardmxvideo.local` (autenticació SSH sense contrasenya). Si el nom no es resol, `xavier@192.168.1.105`.
- Targeta SD nova des del 19/12/2026 (la vella es guarda sense tocar; vegeu `ESTAT_PROJECTE.md`).
- Després d'un desplegament interromput, comprova el `md5sum` de tots els fitxers abans de tornar a executar `install.sh`.
- Directori de desplegament: `~/ardmx-media` i instal·lació a `/opt/ardmx-media`.
- Sistema: Raspberry Pi OS / Debian; fitxer d'arrencada actiu: `/boot/firmware/config.txt`.
- Els scripts fan servir `/dev/serial0`; el port ha de ser la UART PL011 (`/dev/ttyAMA0`).
- `src/ardmx_media/dmx.py` rep DMX512 a 250000 baud, 8N2 i reutilitza `LectorDMX`.
- `src/ardmx_media/reproductor.py` controla la pantalla i, més endavant, vídeos i efectes.

## Desplegament i proves

- Després de qualsevol canvi, desplega el projecte a `~/ardmx-media` i executa `sudo ./install.sh`: ho fa `./desplega.sh` des del PC (Git Bash), que també gestiona la protecció de només lectura si és activa (`ardmx-media-proteccio estat`).
- Prova sempre el codi desplegat per SSH a `xavier@ardmxvideo.local`; no donis una prova local per vàlida com a prova de la Pi.
- Comprovació de sintaxi: `ssh xavier@ardmxvideo.local 'python3 -m py_compile /opt/ardmx-media/src/ardmx_media/*.py'`.
- Estat del servei: `ssh xavier@ardmxvideo.local 'sudo systemctl status ardmx-media.service --no-pager'`.
- Registre: `ssh xavier@ardmxvideo.local 'sudo journalctl -u ardmx-media.service -n 30'`.
- Canals en directe sense aturar el servei: `ssh -t xavier@ardmxvideo.local ardmx-media-monitor` (o `ardmx-media-monitor --un-cop`).
- Ordres al servei en marxa (capa d'ordres, com l'app a la v2): `ssh xavier@ardmxvideo.local ardmx-media-ctl estat` (`ardmx-media-ctl ajuda` per a la llista). Sòcol: `/run/ardmx-media-ctl/ordres.sock`.
- La prova funcional requereix una font DMX connectada a la UART i, en passos visuals, el projector per HDMI.

## Pantalla

- Sense Weston ni cap compositor: `ardmx-media.service` arrenca un sol `mpv --vo=gpu --gpu-context=drm --drm-connector=HDMI-A-1 --drm-mode=1920x1080 --hwdec=no`, controlat per IPC a `/run/ardmx-media/mpv.sock`.
- La carta d'ajust és `/opt/ardmx-media/carta.png` (es genera al PC amb `generar_carta.py`). Només surt sense DMX; amb DMX mana la capa d'imatge (canals 1 a 5).
- El monitor Samsung, en repòs, no dona EDID. Per això `cmdline.txt` porta `video=HDMI-A-1:1920x1080MR@60D` (el mode sense `MR` no el suporta la Zero 2W). Sense EDID tampoc hi ha àudio HDMI (només afecta `sortida = hdmi`).
- `contrast` de l'`mpv` fa la brillantor (-100 = negre pur); una capa per sobre no funciona.

## So

- Tot pel DAC PCM5102A (`dtoverlay=hifiberry-dac`, targeta `sndrpihifiberry`) amb mescla dmix: dispositiu ALSA `ardmx_dac` de `/etc/alsa/conf.d/60-ardmx-media.conf`. `config.ini` `[so] sortida = i2s`; `hdmi` només per a proves.
- Alimentació de l'espectacle: convertidor de 12 V a 5 V pels pins 2 (+5 V) i 6 (GND), res al connector `PWR`; provat el 21/12/2026 amb tota la càrrega, sense caigudes ni soroll. Convertidor: regulador LM2596 de 2 A amb voltímetre: sortida ajustada a 5,1–5,2 V mesurada als pins de la Pi amb el vídeo en marxa, potenciòmetre fixat amb laca o cola perquè no es desajusti, i placa muntada amb separadors. Per a proves, una font de paret de 2,5 A o més: per l'USB de l'ordinador el DAC fa un murmuri constant, i amb 2 A es reinicia amb el vídeo 1080p, la música i un efecte alhora.
- Capa de so: dos `mpv` només d'àudio (`/run/ardmx-media/so-a.sock`, `so-b.sock`) per al fos encadenat; efectes: un altre (`efectes.sock`). La imatge d'un efecte `.mp4` la fa l'`mpv` de la pantalla amb `aid=no`.
- Continguts de so: `/srv/ardmx-media/audio/` (`.mp3`, `.wav`) i `/srv/ardmx-media/efectes/` (`.mp3`, `.wav`, `.mp4`).
- Només un procés pot tenir la pantalla DRM: abans de provar un `mpv` a mà, atura `ardmx-media.service`.
- Per què `vo=gpu` i `hwdec=no`: a la Zero 2W, `--vo=drm` o `--hwdec=v4l2m2m-copy` perden la meitat de les imatges d'un vídeo 1080p30; `vo=gpu` amb descodificació per CPU el reprodueix sense pèrdues (~165 % CPU).
- Continguts: `/srv/ardmx-media/visual/` (`.mp4`, `.jpg`, `.png`), numerats pel prefix del nom. Des del pas 9 són a la partició de dades (`/data/ardmx-media/continguts`, i `config.ini` a `/data/ardmx-media/config`), muntades a les rutes de sempre amb *bind* a `/etc/fstab`. La llista es llegeix en arrencar el servei: després de copiar fitxers, `sudo systemctl restart ardmx-media`.

## Configuració d'arrencada (rollback)

A la targeta nova no hi ha el prototip antic (Weston). Les còpies originals de la imatge són a `/boot/firmware/*.ardmx-backup-original`.

Per tornar a veure la consola a l'arrencada (i la consola sèrie de sèrie, que ocupa la UART del DMX): `sudo cp -a /boot/firmware/cmdline.txt.ardmx-backup-original /boot/firmware/cmdline.txt && sudo reboot`.

Si la Pi no respon per SSH: treure la targeta i, des del PC, copiar a la partició `bootfs` `cmdline.txt.ardmx-backup-original` sobre `cmdline.txt`.
