# Còpia de la configuració de la Raspberry Pi

Targeta SD nova, configurada el 19/12/2026. Còpies informatives dels fitxers reals.
Sense contrasenyes, claus ni credencials.

## Fitxers (targeta nova)

- `cmdline.txt`: línia activa (consola a tty3, HDMI forçat, `quiet`, sense consola sèrie).
- `cmdline.txt.original`: la de la imatge de Raspberry Pi OS (a la Pi: `/boot/firmware/cmdline.txt.ardmx-backup-original`).
- `config.txt`: activa; respecte a l'original només afegeix `dtoverlay=miniuart-bt` (`enable_uart=1` ja hi era).
- `config.txt.original`: la de la imatge (a la Pi: `/boot/firmware/config.txt.ardmx-backup-original`).
- `config.ini`: `/etc/ardmx-media/config.ini`.
- `ardmx-media.service`: unitat instal·lada.
- `estat_serveis.txt`: serveis habilitats i emmascarats, i `md5sum` dels visuals i de la carta.
- `antiga/`: fitxers de la targeta vella (fins al 18/12), amb el prototip Weston.

## Tornar enrere

Configuració d'arrencada original (torna la consola i la consola sèrie, que ocupa la UART del DMX):

```bash
sudo cp -a /boot/firmware/cmdline.txt.ardmx-backup-original /boot/firmware/cmdline.txt
sudo cp -a /boot/firmware/config.txt.ardmx-backup-original /boot/firmware/config.txt
sudo reboot
```

Si la Pi no respon per SSH: treure la targeta i, des del PC, copiar a la partició `bootfs` els fitxers `*.ardmx-backup-original` sobre `cmdline.txt` i `config.txt`.

Tornar a l'estat validat del codi: `git checkout pas2-validat`, desplegar a `~/ardmx-media` i `sudo ./install.sh`.

Reconstruir una targeta des de zero: Raspberry Pi Imager (Lite 64 bits, hostname `ardmxvideo`, usuari `xavier`, clau SSH del PC, Wi-Fi), aplicar `config.txt` i `cmdline.txt` d'aquí (amb el PARTUUID de la targeta nova), emmascarar `getty@tty1`, `serial-getty@ttyAMA0` i `serial-getty@ttyS0`, desplegar i `sudo ./install.sh`, i copiar els visuals (originals a la carpeta del projecte del PC).
