# ARDMX Media

Sistema per a Raspberry Pi Zero 2 W que rep DMX512 per UART i reprodueix vídeos i fotos per HDMI amb `mpv`.

## Estat validat (pas 2, 19/12/2026)

- Recepció DMX512 a 250000 baud, 8N2, per `/dev/serial0` → `/dev/ttyAMA0`.
- Un sol `mpv` permanent (`--vo=gpu --gpu-context=drm --hwdec=no`) controlat per IPC.
- Sense DMX: carta d'ajust (a l'arrencada i 5 s després de perdre'l).
- Amb DMX, el canal 1 tria el visual de `/srv/ardmx-media/visual/` pel prefix numèric del nom: 0 o sense fitxer, negre; vídeo en bucle; foto fixa. Filtre de 3 trames.
- Arrencada sense text de consola a la pantalla.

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
