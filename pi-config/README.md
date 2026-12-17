# Snapshot de configuració de la Raspberry Pi

Capturat des de `xavier@ardmxvideo.local` el 2026-12-17. Són còpies informatives dels fitxers reals, no s'han d'aplicar cegament.

## Fitxers

- `cmdline.txt`: línia activa del kernel, amb `video=HDMI-A-1:1920x1080@60D`.
- `cmdline.txt.backup-before-hdmi`: còpia d'abans d'afegir el mode HDMI.
- `cmdline.txt.backup-pre-reboot`: còpia creada abans del reinici de validació.
- `config.txt`: configuració activa; inclou `enable_uart=1`, `dtoverlay=miniuart-bt` i `dtoverlay=vc4-kms-v3d`.
- `ardmx-weston.service`: unitat Weston kiosk.
- `ardmx-video.service`: unitat del prototip antic.
- `ardmx-media.service`: unitat nova encara no validada completament.

## Rollback de cmdline

Abans de canviar-lo, copia el fitxer actiu. Per revertir el forçat HDMI:

```bash
sudo cp -a /boot/firmware/cmdline.txt.ardmx-carta-backup-before-hdmi /boot/firmware/cmdline.txt
sudo reboot
```

Aquesta configuració no conté contrasenyes, claus ni credencials. No hi ha cap canvi a `config.txt` registrat en aquest pas.
