# Snapshot de configuració de la Raspberry Pi

Capturat des de `xavier@ardmxvideo.local` el 2026-12-17. Són còpies informatives dels fitxers reals, no s'han d'aplicar cegament.

## Fitxers

- `cmdline.txt`: línia activa del kernel (18/12/2026), amb `video=HDMI-A-1:1920x1080@60D quiet logo.nologo vt.global_cursor_default=0`.
- `cmdline.txt.backup-before-quiet`: còpia d'abans d'afegir `quiet logo.nologo vt.global_cursor_default=0` (a la Pi: `/boot/firmware/cmdline.txt.ardmx-backup-before-quiet`).
- `cmdline.txt.backup-before-hdmi`: còpia d'abans d'afegir el mode HDMI.
- `cmdline.txt.backup-pre-reboot`: còpia creada abans del reinici de validació.
- `config.txt`: configuració activa; inclou `enable_uart=1`, `dtoverlay=miniuart-bt` i `dtoverlay=vc4-kms-v3d`.
- `ardmx-weston.service`: unitat Weston kiosk.
- `ardmx-video.service`: unitat del prototip antic.
- `ardmx-media.service`: unitat nova encara no validada completament.

## Rollback de cmdline

Per treure només els paràmetres de consola:

```bash
sudo cp -a /boot/firmware/cmdline.txt.ardmx-backup-before-quiet /boot/firmware/cmdline.txt
sudo reboot
```

Per treure també el mode HDMI forçat:

Abans de canviar-lo, copia el fitxer actiu. Per revertir el forçat HDMI:

```bash
sudo cp -a /boot/firmware/cmdline.txt.ardmx-carta-backup-before-hdmi /boot/firmware/cmdline.txt
sudo reboot
```

Aquesta configuració no conté contrasenyes, claus ni credencials. No hi ha cap canvi a `config.txt` registrat en aquest pas.
