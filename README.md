# ARDMX Media

Sistema per a Raspberry Pi Zero 2 W que rep DMX512 per UART i reprodueix vídeos i fotos per HDMI amb `mpv`.

## Estat validat (passos 1 a 8, 21/12/2026)

- Recepció DMX512 a 250000 baud, 8N2, per `/dev/serial0` → `/dev/ttyAMA0`. 12 canals des de l'adreça configurada.
- Un sol `mpv` permanent (`--vo=gpu --gpu-context=drm --hwdec=no`, sortida 1920×1080) controlat per IPC.
- Sense DMX: carta d'ajust (a l'arrencada i 5 s després de perdre'l).
- Capa d'imatge: visual (canal 1, pel prefix numèric del nom a `/srv/ardmx-media/visual/`), modes bucle / un cop / pausa / stop (canal 2), brillantor (canal 3), fos en canviar de visual (canal 4) i volum del vídeo (canal 5). Visual, àudio, efecte i modes amb filtre de 3 trames.
- Per veure i sentir un visual, la brillantor i el volum han d'estar a 255 (0 = negre i silenci).
- Monitor en directe: `ardmx-media-monitor`.
- Arrencada sense text de consola a la pantalla.
- So pel DAC PCM5102A (I²S, `dtoverlay=hifiberry-dac`) amb mescla ALSA dmix (`alsa/60-ardmx-media.conf`). La Pi s'alimenta amb un convertidor de 12 V a 5 V pels pins 2 (+5 V) i 6 (GND).
- Capa de so (canals 6–9, música de `/srv/ardmx-media/audio/` amb fos encadenat) i efectes (canals 10–12, `/srv/ardmx-media/efectes/`; un `.mp4` només es veu amb el Visual a 0).
- Alimentació: convertidor de 12 V a 5 V (LM2596, 2 A) pels pins 2 i 6, ajustat a 5,1–5,2 V als pins, amb el potenciòmetre fixat i la placa amb separadors. Validat amb tota la càrrega el 21/12/2026. Per a proves al banc, font de paret de 2,5 A o més pel `PWR` (amb 2 A es reinicia amb tota la càrrega).
- Capa d'ordres (`ordres.py`) i `ardmx-media-ctl`: estat, versió, adreça i sortida en calent, llista de continguts, proves i «identifica't».
- Pendent: sistema de només lectura (pas 9).

## Components

- `src/ardmx_media/main.py`: bucle principal i registre.
- `src/ardmx_media/dmx.py`: receptor i descodificador DMX512.
- `src/ardmx_media/imatge.py`: capa d'imatge, visual i els 4 modes.
- `src/ardmx_media/canals.py`: descodificació dels 12 canals i filtre de canvis.
- `tools/ardmx-media-monitor`: canals i trames/s en directe, sense aturar el servei.
- `src/ardmx_media/continguts.py`: llista numerada de continguts.
- `src/ardmx_media/reproductor.py`: control de `mpv`.
- `src/ardmx_media/config.py`: configuració (`/etc/ardmx-media/config.ini`).
- `systemd/ardmx-media.service`: servei.
- `pi-config/`: còpia de la configuració d'arrencada de la Pi i instruccions per tornar enrere.

## Desplegament

Equip: `xavier@ardmxvideo.local` (o `xavier@192.168.1.105`). Directori instal·lat: `/opt/ardmx-media`.

```bash
git archive $(git write-tree) | ssh xavier@ardmxvideo.local 'tar -x -C ~/ardmx-media'
ssh xavier@ardmxvideo.local 'cd ~/ardmx-media && sudo ./install.sh'
```

Continguts nous:

```bash
scp 04_nom.mp4 xavier@ardmxvideo.local:/srv/ardmx-media/visual/
ssh xavier@ardmxvideo.local 'sudo systemctl restart ardmx-media'
```

## Estat i registre

```bash
sudo systemctl status ardmx-media.service --no-pager
sudo journalctl -u ardmx-media.service -n 30
```

Cada canvi s'ha de validar a la Raspberry Pi per SSH. Estat detallat: `ESTAT_PROJECTE.md`. Especificació: `ESPECIFICACIO_v1.md`.
