# Estat del projecte ARDMX Media

Data: 17 de desembre de 2026

## Pas actual

**Pas 2 tancat i validat per l'usuari el 18/12/2026** (subpassos 1, 2b, 2c i consola amagada). Pendent: decidir si es fusiona `proves` a `main` i començar el pas 3.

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
- Fitxers de prova provisionals a `visual/`: `01_prova_amb_so.mp4` (enllaç a `~/videos/MOVIE.mp4`, 1080p amb so), `02_prova_sense_so.mp4` (640×352 sense àudio), `03_prova_foto.png` (logo).
- Proves locals: 37, totes correctes.
- **Validat a la pantalla (18/12):** canal 0 negre; 1 vídeo 1080p amb so per HDMI; 2 vídeo sense so (el fitxer de prova no té pista d'àudio, es va fer amb `ffmpeg -an`); 3 foto fixa; 4 (sense fitxer) negre; el vídeo torna a començar sol en acabar; sense DMX la carta als 5 s.
- En tornar el DMX després de la carta, el vídeo **torna a començar des del principi**. L'usuari ho accepta així; la pausa i la represa es faran al pas 4 amb el canal de mode.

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

## Estat de la Pi

- Després d'afegir `video=HDMI-A-1:1920x1080@60D` a `cmdline.txt` i reiniciar, l'usuari informa que la pantalla es manté negra però respon als canvis de canal DMX.
- El backup original existeix com `/boot/firmware/cmdline.txt.ardmx-carta-backup`.
- També s'ha fet `/boot/firmware/cmdline.txt.ardmx-carta-backup-before-hdmi` abans del reinici de validació.
- Des del 18/12: `ardmx-media` actiu i habilitat; `ardmx-weston` i `ardmx-video` deshabilitats; `getty@tty1` emmascarat.
- No s'ha modificat `config.txt` en aquest pas. El snapshot inclou `enable_uart=1`, `dtoverlay=miniuart-bt` i `dtoverlay=vc4-kms-v3d`.
- La UART és `/dev/serial0` -> `/dev/ttyAMA0`.

La pantalla negra que es veu ara no confirma que `carta.png` s'estigui reproduint. El servei instal·lat de Media encara depèn de Weston; el pas demanat ara és retirar Weston i provar `mpv --vo=drm` com a procés únic.

Els snapshots sense secrets són a `pi-config/`. No contenen contrasenyes ni claus.

## Ordres i resultats observats

El paràmetre HDMI després del reinici:

```text
console=tty1 root=PARTUUID=b7ae8210-02 rootfstype=ext4 fsck.repair=yes rootwait cfg80211.ieee80211_regdom=ES video=HDMI-A-1:1920x1080@60D
```

La comprovació dels backups va mostrar:

```text
-rwxr-xr-x 1 root root 108 Dec 10 09:17 /boot/firmware/cmdline.txt.ardmx-carta-backup
-rwxr-xr-x 1 root root 108 Dec 10 09:17 /boot/firmware/cmdline.txt.ardmx-carta-backup-before-hdmi
```

Estats dels serveis després del reinici, en l'ordre Weston, prototip antic, Media:

```text
active
inactive
active
```

Mostres recents de `journalctl -u ardmx-media.service`:

```text
2026-12-17 17:08:38,455 INFO estat adreça=1 trames/s=9.8 errors=0 descartades=1 breaks/s=9.9 bytes/s=1889 start=0x00
2026-12-17 17:09:09,056 INFO estat adreça=1 trames/s=13.8 errors=0 descartades=0 breaks/s=13.8 bytes/s=2153 start=0x00
2026-12-17 17:10:10,252 INFO estat adreça=1 trames/s=15.5 errors=0 descartades=0 breaks/s=15.5 bytes/s=2153 start=0x00
2026-12-17 17:12:32,961 INFO estat adreça=1 trames/s=8.7 errors=0 descartades=2 breaks/s=8.9 bytes/s=1708 start=0x00
2026-12-17 17:12:43,071 INFO estat adreça=1 trames/s=12.8 errors=0 descartades=0 breaks/s=12.8 bytes/s=2053 start=0x00
```

No s'han vist errors de trama en aquestes mostres. Les trames/s han oscil·lat, i s'han observat 0–2 trames descartades en les mostres mostrades.

## Codi i assets

- El prototip antic és la referència de rollback: `ardmx-video.service` + `ardmx-weston.service` + `dmx_video.py`.
- El nou `ardmx-media.service` i el codi nou encara no estan validats per a ús visual.
- La carta `carta.png` és 1920×1080, logo centrat sense deformar i text `ARDMX Media` a sota.
- `logo.png`, `carta.png` i `generar_carta.py` són al worktree local.
- Els assets s'han copiat a `~/ardmx-media/assets/`, però l'instal·lador espera `logo.png` i `carta.png` a l'arrel de `~/ardmx-media`; cal corregir aquest camí abans d'instal·lar.
- Les proves locals abans d'aquesta darrera actualització van passar: 17 proves.

## Què falla o falta

- La pantalla després del boot és negra i els canals encara responen, però no s'ha demostrat que `mpv` en DRM mostri la carta.
- Weston ha reportat en proves anteriors `DRM: head 'HDMI-A-1' ... disconnected`, desactivant la sortida.
- En el nou stack, `mpv`/Weston han entrat en reinicis o en estat de pantalla negra; per això no s'ha connectat el canvi de clips al pas 2.
- L'IPC de MPV no s'ha mesurat amb èxit de forma repetible.
- El prototip antic s'ha de mantenir disponible com a rollback fins que la carta en DRM estigui validada visualment.

## GitHub

- `main` continua al darrer pas validat.
- El codi i assets no validats són a la branca `proves`.
- Snapshot/implementació actual: commit `16219f4` (`Proves pas 2 DRM: assets, estat i snapshots Pi`).
- `pi-config/` conté snapshots sense credencials dels fitxers d'arrencada i unitats de systemd.
- No s'ha fet merge a `main`.

## Següent acció

1. Assegurar que `logo.png` i `carta.png` es copien a `/opt/ardmx-media/` pel camí correcte.
2. La còpia de seguretat de `cmdline.txt` existeix i el paràmetre forçat s'ha verificat després del reinici.
3. Executar un sol `mpv --vo=drm` mostrant només `carta.png`, sense Weston, DMX ni nou servei.
4. L'usuari valida visualment la carta. No continuar a negre/DMX fins que aquest subpas sigui aprovat.

## Què ha de validar l'usuari

- Després del reinici, hi ha pantalla negra i la Pi continua responent a DMX.
- En el subpas actual, `carta.png` ocupa tota la pantalla, és llegible i no apareix text de consola, barra Weston ni OSD.
- Confirmar si HDMI mostra carta després d'arrencar MPV directe DRM/KMS.

## Estratègia

Seguir l'especificació actual: abandonar Weston per al pas 2 i usar un únic `mpv` permanent amb backend DRM/KMS i IPC. Fer-ho gradualment, sense canviar `config.txt`, `cmdline.txt` i codi alhora. `cmdline.txt` ja s'ha modificat; mantenir-ne els backups i no tocar `config.txt`.

## Rollback

Per restaurar el prototip antic, aturar `ardmx-media.service` i arrencar `ardmx-weston.service` i `ardmx-video.service`. Per retirar el mode HDMI forçat, restaurar `/boot/firmware/cmdline.txt.ardmx-carta-backup-before-hdmi` a `cmdline.txt` i reiniciar. No es canvien Wi-Fi ni SSH.
