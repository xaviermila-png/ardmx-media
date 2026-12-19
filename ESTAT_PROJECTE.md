# Estat del projecte ARDMX Media

Data: 19 de desembre de 2026

## Pas actual

**Pas 2 tancat i validat per l'usuari el 18/12/2026** (subpassos 1, 2b, 2c i consola amagada), i **tornat a validar el 19/12/2026 amb la targeta SD nova** (etiqueta `pas2-validat`). Pendent: decidir si es fusiona `proves` a `main` i començar el pas 3.

- Subpas 1 (17/12): un `mpv` llançat a mà mostra `carta.png` per HDMI; validat visualment.
- Subpas 2b (18/12, validat): `ardmx-media.service` sense Weston, un sol `mpv` amb IPC. Amb DMX negre; sense DMX la carta als 5 s; el projector es recupera; el reinici sense DMX mostra la carta.

### Subpas 2c (18/12)

- Continguts a `/srv/ardmx-media/visual/` (`.mp4`, `.jpg`, `.png`), numerats pel prefix del nom. Sense número o fora de 1..255 s'ignoren; números repetits fan servir el primer per ordre alfabètic. Tot s'anota al registre. La llista es llegeix en arrencar el servei.
- Canal 1 (Base+0) amb filtre de 3 trames: 0 → negre; número sense fitxer → negre (avís al registre); número amb fitxer → vídeo en bucle o foto fixa. Sense DMX, la carta als 5 s com al 2b.
- `--audio=no` tret: els vídeos amb so sonen per la sortida per defecte (HDMI). El DAC és al pas 6.
- **Canvi de sortida de vídeo**: `--vo=gpu --gpu-context=drm --hwdec=no`. Mesures amb un 1080p30 H.264 (10–25 s):

  | Opcions | CPU | Imatges perdudes |
  |---|---|---|
  | `--vo=drm --hwdec=v4l2m2m-copy` (2b) | 236 % | 156 / 10 s |
  | `--vo=gpu --hwdec=v4l2m2m-copy` | 82 % | 164 / 10 s |
  | `--vo=gpu --hwdec=no` | 165 % | 0 / 25 s, 50 °C, sense throttling |
  | `--vo=gpu-next` | — | mpv es tanca |

  Un vídeo 640×352 fa ~73 % de CPU; una foto, 0 %.
- L'IPC desactiva els esdeveniments de mpv i descarta les respostes, perquè el sòcol no s'ompli.
- `install.sh` crea `visual/`, `audio/` i `efectes/` amb propietat de l'usuari `xavier` (per copiar per `scp`).
- Fitxers de prova: vegeu «Targeta SD nova (19/12)».
- Proves locals: 37, totes correctes.
- **Validat a la pantalla (18/12):** canal 0 negre; 1 vídeo 1080p amb so per HDMI; 2 vídeo sense so (el fitxer de prova no té pista d'àudio, es va fer amb `ffmpeg -an`); 3 foto fixa; 4 (sense fitxer) negre; el vídeo torna a començar sol en acabar; sense DMX la carta als 5 s.
- En tornar el DMX després de la carta, el vídeo **torna a començar des del principi**. L'usuari ho accepta així; la pausa i la represa es faran al pas 4 amb el canal de mode.

### Fotos grans (18/12)

- La GPU de la Zero 2W (VideoCore IV) no admet textures de més de 2048 px: `03_estrella_reis.jpg` (2688×1512) es veia amb els colors trencats. Ara les fotos (`.jpg`, `.png`) es carreguen amb l'opció per fitxer `vf=[lavfi=[scale=1920:1080:force_original_aspect_ratio=decrease]]` (reducció per CPU, sense deformar). Els vídeos no canvien. Validat a la pantalla el 19/12.

### Targeta SD nova (19/12)

- **Què va passar:** un desplegament (`git archive | ssh tar`) es va tallar per un reinici a mitja transferència i va deixar `~/ardmx-media/carta.png` truncada; `install.sh` la va copiar a `/opt`. Resultat: sense DMX no sortia la carta (negre, o la consola). A més, la Pi va deixar d'obtenir adreça per DHCP: associada a la Wi-Fi (el router la veia a -47 dBm) però sense IP, també després de reiniciar el router. Sense SSH ni teclat no es va poder diagnosticar: `systemd.run=` a `cmdline.txt` i `cloud-init` (canviant `instance_id`) no van executar res en aquest sistema.
- **Solució:** targeta nova amb Raspberry Pi OS Lite 64 bits (trixie, imatge del 18/12/2026) gravada amb Raspberry Pi Imager: hostname `ardmxvideo`, usuari `xavier`, clau SSH del PC, Wi-Fi `wifi_xmila24`, país ES. Amb la targeta nova la Wi-Fi va bé (192.168.1.105, `throttled=0x0`): el maquinari està bé. La targeta vella es guarda sense tocar (marcada «ARDMX vella»); a la seva partició `bootfs` hi queden `user-data`/`meta-data` originals restaurats i `cmdline.txt` amb la consola a tty1.
- **Configuració aplicada a la targeta nova** (còpies `*.ardmx-backup-original` a `/boot/firmware/`):
  - `config.txt`: `enable_uart=1` (ja hi era) i `dtoverlay=miniuart-bt` a `[all]`. `/dev/serial0` → `ttyAMA0`.
  - `cmdline.txt`: `console=tty3 root=PARTUUID=315f8664-02 rootfstype=ext4 fsck.repair=yes rootwait cfg80211.ieee80211_regdom=ES video=HDMI-A-1:1920x1080@60D quiet logo.nologo vt.global_cursor_default=0 loglevel=3` (sense `console=serial0`, que ocuparia la UART del DMX).
  - Emmascarats `serial-getty@ttyAMA0`, `serial-getty@ttyS0` i `getty@tty1`.
  - Projecte desplegat i `sudo ./install.sh`. `ardmx-weston` i `ardmx-video` no existeixen a la targeta nova.
- **Visuals:** `01_movie.mp4` (1080p amb so), `02_video_20220718_sense_so.mp4` (sense àudio, `ffmpeg -c copy -an`), `03_estrella_reis.jpg`. Els originals són a la carpeta del projecte al PC (no al repositori).
- **Validat a la pantalla (19/12):** carta sense DMX i en perdre'l, negre amb 0, vídeos 1 i 2, foto 3.
- **Lliçó:** després d'un desplegament interromput, comprovar el `md5sum` de tots els fitxers (no només el que ha canviat) abans de tornar a executar `install.sh`.

### So per HDMI

- Funciona després del reinici del 18/12: l'EDID es llegeix bé (256 bytes, monitor `C32F391`, 1 format d'àudio).
- Abans fallava (`couldn't open play stream: Unknown error 524`) perquè l'EDID era buit: la pantalla estava apagada o no responia quan es va detectar. Amb `video=...D` la imatge surt igualment, però **si la Pi arrenca amb la pantalla apagada, no hi ha so per HDMI** fins que es torni a llegir l'EDID. No afecta la v1, perquè el so anirà pel DAC (pas 6).

### Consola a l'arrencada (18/12)

1. Afegit `quiet logo.nologo vt.global_cursor_default=0`. Còpia prèvia: a la Pi `/boot/firmware/cmdline.txt.ardmx-backup-before-quiet`; al repositori `pi-config/cmdline.txt.backup-before-quiet`.
2. Al reinici continuava sortint, dues vegades, la sortida de `e2fsck` de l'initramfs (`rootfs: recovering journal` …). L'initramfs escriu directament a la consola (`console=tty1`), i `quiet` no ho amaga. El text surt dos cops perquè es torna a dibuixar quan el controlador vc4 pren la pantalla. L'apagada anterior **es va fer tallant el corrent**, per això calia recuperar el journal; a l'espectacle passarà a cada arrencada fins al pas 9.
3. Canviat `console=tty1` per `console=tty3` i afegit `loglevel=3`. Còpia prèvia: a la Pi `/boot/firmware/cmdline.txt.ardmx-backup-before-tty3`; al repositori `pi-config/cmdline.txt.backup-before-tty3`.

Línia actual (una sola línia, sense salt final; també a `pi-config/cmdline.txt`):

```text
console=tty3 root=PARTUUID=b7ae8210-02 rootfstype=ext4 fsck.repair=yes rootwait cfg80211.ieee80211_regdom=ES video=HDMI-A-1:1920x1080@60D quiet logo.nologo vt.global_cursor_default=0 loglevel=3
```

Comprovació amb un **tall de corrent** (18/12, validat per l'usuari):

- La pantalla queda neta fins que surt la carta: sense text, cursor ni logo.
- L'SSH funciona; `ardmx-media` actiu i habilitat; `ardmx-weston` i `ardmx-video` deshabilitats; `systemctl is-system-running` = `running`.
- `journalctl -b` mostra l'arrencada sencera (879 línies, des de `Booting Linux`).
- `fsck` de l'arrel s'executa igualment a l'initramfs: `/run/initramfs/fsck.log` mostra `rootfs: recovering journal` … `rootfs: clean`.
- `ardmx-media` arrenca uns 10 s després del kernel. `systemd-analyze`: 5,3 s kernel + 38,2 s espai d'usuari (la xarxa i altres serveis acaben més tard, però el servei no els espera).
- El registre és volàtil (no hi ha journal persistent): no es pot veure l'arrencada anterior. Les hores del principi de l'arrencada són les que tenia desades `fake-hwclock`, i salten quan s'ajusta el rellotge per NTP.

Rollback:

- Tornar a la consola a tty1: `sudo cp -a /boot/firmware/cmdline.txt.ardmx-backup-before-tty3 /boot/firmware/cmdline.txt && sudo reboot`.
- Treure també `quiet` i companyia: `sudo cp -a /boot/firmware/cmdline.txt.ardmx-backup-before-quiet /boot/firmware/cmdline.txt && sudo reboot`.
- Si la Pi no arrenca o no respon per SSH: treure la targeta i, des d'un PC, copiar a la partició d'arrencada `cmdline.txt.ardmx-backup-before-tty3` sobre `cmdline.txt`.

## Estat de la Pi (19/12/2026)

- Targeta SD nova: Raspberry Pi OS Lite 64 bits (Debian 13 trixie, imatge del 18/12/2026), kernel 6.18. Adreça 192.168.1.105 (si `ardmxvideo.local` no es resol, fer servir l'adreça).
- `ardmx-media` actiu i habilitat. `getty@tty1`, `serial-getty@ttyAMA0` i `serial-getty@ttyS0` emmascarats. A la targeta nova no hi ha `ardmx-weston` ni `ardmx-video`.
- UART del DMX: `/dev/serial0` → `/dev/ttyAMA0` (`enable_uart=1`, `dtoverlay=miniuart-bt`).
- `cmdline.txt`: consola a tty3, HDMI forçat a 1920×1080, `quiet`, sense consola sèrie.
- Visuals: `01_movie.mp4`, `02_video_20220718_sense_so.mp4`, `03_estrella_reis.jpg`.
- Còpies sense secrets a `pi-config/` (targeta nova) i `pi-config/antiga/` (targeta vella).

## Codi

- `src/ardmx_media/main.py`: bucle principal; decideix carta / negre / fitxer segons el DMX.
- `src/ardmx_media/dmx.py`: `LectorDMX` (250000 baud, 8N2).
- `src/ardmx_media/canals.py`: lectura de canals i filtre de 3 trames.
- `src/ardmx_media/continguts.py`: llista numerada de `visual/`.
- `src/ardmx_media/reproductor.py`: un sol `mpv` amb IPC; fotos reduïdes a 1920×1080.
- `src/ardmx_media/config.py`: `/etc/ardmx-media/config.ini`.
- `carta.png` (1920×1080) es genera amb `generar_carta.py`.
- Proves locals: `.venv/Scripts/python.exe -m unittest discover -s tests`, totes correctes.

## Què falta (v1)

- Pas 3: lectura dels 12 canals i eina `ardmx-media-monitor`.
- Pas 4: modes de reproducció i brillantor. Pas 5: fosos. Pas 6: so pel DAC.
- Pas 9: sistema de només lectura (protegeix la targeta dels talls de corrent). Cal confirmació de l'usuari abans de fer-lo.

## GitHub

- `main`: pas 1. No s'ha fet merge.
- `proves`: pas 2 validat. Etiqueta `pas2-validat` a l'estat validat del 19/12/2026.
- Els vídeos i les fotos de l'espectacle no van al repositori (`.gitignore`); els originals són a la carpeta del projecte del PC.

## Següent acció

1. Decidir si es fusiona `proves` a `main`.
2. Començar el pas 3.

## Rollback

- Codi: `git checkout pas2-validat`, desplegar a `~/ardmx-media` i `sudo ./install.sh`.
- Arrencada: `sudo cp -a /boot/firmware/cmdline.txt.ardmx-backup-original /boot/firmware/cmdline.txt` (i el mateix amb `config.txt`), i `sudo reboot`. Sense SSH: des del PC, a la partició `bootfs`.
- Detalls a `pi-config/README.md`. No es canvien Wi-Fi ni SSH.
