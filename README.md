# ARDMX Media

Sistema per a Raspberry Pi Zero 2 W que rep DMX512 per UART i selecciona la reproducció d'àudio i/o vídeo amb `mpv`.

## Estat actual validat

- Recepció DMX512 a 250000 baud, 8N2 per `/dev/serial0`.
- UART PL011 a `/dev/ttyAMA0`.
- Classe `LectorDMX` reaprofitada del prototip.
- Canvi d'adreça aplicat en calent.
- Configuració per defecte i desament atòmic.
- Lectura robusta davant `SerialException`.
- Estructura base del servei `ardmx-media.service`.

## Components

- `src/ardmx_media/dmx.py`: receptor i descodificador DMX512.
- `src/ardmx_media/config.py`: configuració i desament atòmic.
- `src/ardmx_media/reproductor.py`: superfície i control de reproducció.
- `src/ardmx_media/main.py`: bucle principal i registre.
- `systemd/ardmx-media.service`: servei persistent.

## Execució

```bash
sudo systemctl status ardmx-media.service --no-pager
sudo journalctl -u ardmx-media.service -n 30
```

## Desplegament

L'equip de destinació és `xavier@ardmxvideo.local` i el directori instal·lat és `/opt/ardmx-media`.

```bash
rsync -av src systemd install.sh xavier@ardmxvideo.local:ardmx-media/
ssh xavier@ardmxvideo.local 'cd ~/ardmx-media && sudo ./install.sh'
```

Cada canvi ha de validar-se sobre la Raspberry Pi per SSH.
