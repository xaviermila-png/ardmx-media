# Estat del projecte ARDMX Media

Data: 17 de desembre de 2026

## Pas actual

Pas 2, subpas 2c **desplegat (commit `fb4b112`), pendent de validació de l'usuari**. El subpas 2b es va validar el 18/12/2026.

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

### Problema obert: so per HDMI

- En carregar un vídeo amb so, ALSA dona `couldn't open play stream: Unknown error 524` i mpv continua sense àudio.
- La causa vista a la Pi: l'EDID del connector és buit (0 bytes) i l'ELD no té cap format d'àudio, de manera que el controlador vc4-hdmi refusa l'àudio. Els modes llistats són els de reserva (1024×768…). Pot ser que el projector estigués apagat o no respongués per DDC en el moment de detectar-lo.
- Pendent de comprovar amb el projector encès. A la v1 el so anirà pel DAC (pas 6), així que no bloqueja la imatge.

### Pendent del pas 2 segons l'especificació

- Amagar del tot la consola a l'arrencada (`quiet`, `logo.nologo`, `vt.global_cursor_default=0` a `cmdline.txt`, amb còpia de seguretat prèvia).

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
