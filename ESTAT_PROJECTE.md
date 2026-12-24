# Estat del projecte ARDMX Media

Data: 20 de desembre de 2026

## Pas actual

**Resum (22/12/2026): passos 1 a 8, 9a (partició de dades) i 9b (llapis USB) validats per l'usuari.** Pendent del pas 9: la protecció de només lectura i la prova de 20 talls de corrent, al final del projecte.

Què fa ara el sistema:
- Sense DMX: la carta d'ajust (a l'arrencada i 5 s després de perdre'l), sencera i sense so.
- Amb DMX, a l'adreça 1 (12 canals):
  - Canal 1: visual (0 o sense fitxer, negre; vídeo o foto de `/srv/ardmx-media/visual/`).
  - Canal 2: mode d'imatge (0–63 bucle, 64–127 un cop, 128–191 pausa, 192–255 stop).
  - Canal 3: brillantor (0 negre, 255 original). Canal 4: durada del fos en canviar de visual (0–10 s). Canal 5: volum del vídeo.
  - Canal 6: música (`/srv/ardmx-media/audio/`). Canal 7: mode de so (com el canal 2). Canal 8: volum de la música. Canal 9: durada del fos d'àudio encadenat (0–10 s).
  - Canal 10: efecte (`/srv/ardmx-media/efectes/`), es dispara en canviar a un valor diferent de 0. Canal 11: volum dels efectes. Canal 12: mode de l'efecte (0–127 un cop, 128–255 bucle; canvi del 21/12/2026: el control al màxim fa bucle).
  - Un efecte `.mp4` només es veu amb el canal 1 a 0; amb un visual, només sona.
- So: tot pel DAC PCM5102A (jack), amb mescla dmix (`sortida = i2s` a `config.ini`). `sortida = hdmi` només per a proves.
- Monitor en directe: `ssh -t xavier@192.168.1.105 ardmx-media-monitor`.
- Ordres (com l'app a la v2): `ssh xavier@192.168.1.105 ardmx-media-ctl ...` (`estat`, `versio`, `adreca [N]`, `sortida [i2s|hdmi]`, `visuals`, `audios`, `efectes`, `continguts`, `prova visual|audio|efecte N`, `atura`, `identifica`, `usb`, `usb copia`, `usb desa`, `usb desa copia`; `--json` per veure la resposta crua).
- Important per a les escenes: posar el canal 3 i els volums (canals 5, 8 i 11) a 255, o la pantalla queda negra i sense so.
- **Alimentació de l'espectacle: convertidor de 12 V a 5 V pels pins 2 (+5 V) i 6 (GND), res al connector `PWR`.** Validat el 21/12/2026 amb tota la càrrega durant 10 min: cap caiguda de tensió (`throttled=0x0`), cap reinici i cap soroll al DAC. Convertidor: regulador LM2596 de 2 A amb voltímetre: sortida ajustada a 5,1–5,2 V mesurada als pins de la Pi amb el vídeo en marxa, potenciòmetre fixat amb laca o cola perquè no es desajusti, i placa muntada amb separadors. Per a proves al banc, una font de paret de 2,5 A o més pel `PWR`: per l'USB de l'ordinador el DAC fa un murmuri constant (vegeu «Pas 6»), i amb una font de 2 A la Pi es reiniciava amb el vídeo 1080p, la música i un efecte alhora (vegeu «Pas 7»).
- Amb `sortida = hdmi`, el so només surt si la Pi arrenca amb el monitor encès (sense EDID no hi ha àudio HDMI).

### Historial

**Pas 2 tancat i validat per l'usuari el 18/12/2026** (subpassos 1, 2b, 2c i consola amagada), i **tornat a validar el 19/12/2026 amb la targeta SD nova** (etiqueta `pas2-validat`). `proves` fusionada a `main` el 19/12/2026. Diagnòstic de trames/s fet (vegeu més avall). **Pas 3 validat per l'usuari el 19/12/2026** amb el monitor i l'app ARDMX (etiqueta `pas3-validat`). **Pas 4 validat per l'usuari el 19/12/2026** (etiqueta `pas4-validat`), amb la correcció de les franges negres. **Pas 5 validat per l'usuari el 20/12/2026** (etiqueta `pas5-validat`).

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
  - `cmdline.txt`: `console=tty3 root=PARTUUID=315f8664-02 rootfstype=ext4 fsck.repair=yes rootwait cfg80211.ieee80211_regdom=ES video=HDMI-A-1:1920x1080MR@60D quiet logo.nologo vt.global_cursor_default=0 loglevel=3` (sense `console=serial0`, que ocuparia la UART del DMX).
  - Emmascarats `serial-getty@ttyAMA0`, `serial-getty@ttyS0` i `getty@tty1`.
  - Projecte desplegat i `sudo ./install.sh`. `ardmx-weston` i `ardmx-video` no existeixen a la targeta nova.
- **Visuals:** `01_movie.mp4` (1080p amb so), `02_video_20220718_sense_so.mp4` (sense àudio, `ffmpeg -c copy -an`), `03_estrella_reis.jpg`. Els originals són a la carpeta del projecte al PC (no al repositori).
- **Validat a la pantalla (19/12):** carta sense DMX i en perdre'l, negre amb 0, vídeos 1 i 2, foto 3.
- **Lliçó:** després d'un desplegament interromput, comprovar el `md5sum` de tots els fitxers (no només el que ha canviat) abans de tornar a executar `install.sh`.

### So per HDMI

- Funciona després del reinici del 18/12: l'EDID es llegeix bé (256 bytes, monitor `C32F391`, 1 format d'àudio).
- Abans fallava (`couldn't open play stream: Unknown error 524`) perquè l'EDID era buit: la pantalla estava apagada o no responia quan es va detectar. Amb `video=...D` la imatge surt igualment, però **si la Pi arrenca amb la pantalla apagada, no hi ha so per HDMI** fins que es torni a llegir l'EDID. No afecta la v1, perquè el so anirà pel DAC (pas 6).

### Consola a l'arrencada (18/12)

1. Afegit `quiet logo.nologo vt.global_cursor_default=0`. Còpia prèvia: a la Pi `/boot/firmware/cmdline.txt.ardmx-backup-before-quiet`; al repositori `pi-config/antiga/cmdline.txt.backup-before-quiet` (targeta vella).
2. Al reinici continuava sortint, dues vegades, la sortida de `e2fsck` de l'initramfs (`rootfs: recovering journal` …). L'initramfs escriu directament a la consola (`console=tty1`), i `quiet` no ho amaga. El text surt dos cops perquè es torna a dibuixar quan el controlador vc4 pren la pantalla. L'apagada anterior **es va fer tallant el corrent**, per això calia recuperar el journal; a l'espectacle passarà a cada arrencada fins al pas 9.
3. Canviat `console=tty1` per `console=tty3` i afegit `loglevel=3`. Còpia prèvia: a la Pi `/boot/firmware/cmdline.txt.ardmx-backup-before-tty3`; al repositori `pi-config/antiga/cmdline.txt.backup-before-tty3` (targeta vella).

Línia actual a la **targeta nova** (19/12; una sola línia, sense salt final; també a `pi-config/cmdline.txt`):

```text
console=tty3 root=PARTUUID=315f8664-02 rootfstype=ext4 fsck.repair=yes rootwait cfg80211.ieee80211_regdom=ES video=HDMI-A-1:1920x1080MR@60D quiet logo.nologo vt.global_cursor_default=0 loglevel=3
```

La de la targeta vella (PARTUUID `b7ae8210-02`) i les seves còpies són a `pi-config/antiga/`.

Comprovació amb un **tall de corrent** (18/12, validat per l'usuari):

- La pantalla queda neta fins que surt la carta: sense text, cursor ni logo.
- L'SSH funciona; `ardmx-media` actiu i habilitat; `ardmx-weston` i `ardmx-video` deshabilitats; `systemctl is-system-running` = `running`.
- `journalctl -b` mostra l'arrencada sencera (879 línies, des de `Booting Linux`).
- `fsck` de l'arrel s'executa igualment a l'initramfs: `/run/initramfs/fsck.log` mostra `rootfs: recovering journal` … `rootfs: clean`.
- `ardmx-media` arrenca uns 10 s després del kernel. `systemd-analyze`: 5,3 s kernel + 38,2 s espai d'usuari (la xarxa i altres serveis acaben més tard, però el servei no els espera).
- El registre és volàtil (no hi ha journal persistent): no es pot veure l'arrencada anterior. Les hores del principi de l'arrencada són les que tenia desades `fake-hwclock`, i salten quan s'ajusta el rellotge per NTP.

Rollback (targeta nova): vegeu «Rollback» al final d'aquest document i `pi-config/README.md`. Les còpies `*.ardmx-backup-before-*` només existeixen a la targeta vella.

## Pas 9b: llapis USB, càrrega i còpia de seguretat (21/12/2026, validat el 22/12/2026)

Decisions de l'usuari (21/12/2026):
- Només amb ordre (a la v2, des de l'app). Endollar el llapis no fa res sol.
- **Tot dins `ardmx-media/`** a l'arrel del llapis, amb `visual/`, `audio/` i `efectes/` a dins. La resta del llapis, inclòs `ardmx-media/LLEGEIX-ARDMX.txt`, no es toca mai.
- **Càrrega** (llapis → Pi), en dos passos: `ardmx-media-ctl usb` mostra què es farà, fitxer per fitxer (`nou`, `substitueix`, `idèntic`, `esborra`, `ignorat`), sense tocar res; `ardmx-media-ctl usb copia` ho fa.
  - Si no hi ha `ardmx-media/`, no fa res i ho diu. Si les carpetes són a l'arrel i no dins `ardmx-media/`, avisa («les carpetes són a l'arrel del llapis: mou-les dins ardmx-media/») i no copia.
  - Mirall per carpeta: cada carpeta que és a `ardmx-media/` queda a la Pi exactament igual; els fitxers de la Pi que no hi són s'esborren. Una carpeta que no és al llapis, a la Pi no es toca.
  - Comparació: no hi ha el número a la Pi → **nou**; mateix número i nom diferent → **substitueix** (el vell, **esborra**); mateix nom i mida diferent → **substitueix**; mateix nom i mateixa mida → byte a byte: diferent → **substitueix**, igual → **idèntic**.
  - En acabar, el servei torna a llegir les llistes sense reiniciar-se. Si s'ha esborrat el que es veu o sona: negre o silenci, i s'anota al registre (un efecte que sonava s'atura).
- **Còpia de seguretat** (Pi → llapis), en dos passos: `ardmx-media-ctl usb desa` mostra el pla; `ardmx-media-ctl usb desa copia` el fa.
  - Mirall a la inversa de les tres carpetes dins `ardmx-media/`, que es creen si no hi són (també si són buides a la Pi). Al llapis queda exactament el que té la Pi, també els fitxers sense número.
  - Sense carpetes amb data i sense la configuració.
  - El llapis es munta amb escriptura només durant la còpia; el pla el munta només de lectura.
  - Abans de copiar es comprova l'espai: tot el que és nou, el que creix en substituir i el temporal del fitxer més gran, més 4 MB. En un llapis FAT32, un fitxer de més de 4 GB surt com a `error` al pla i la còpia no comença.
  - FAT32, exFAT i NTFS no distingeixen majúscules: un fitxer que només canvia de majúscules surt com a `substitueix` i queda amb el nom de la Pi.
- **En totes dues direccions:** primer copia el que és nou o ha canviat; només si totes les còpies han anat bé i el llapis encara respon, esborra els sobrants. Si es treu el llapis, hi ha un error o no hi ha espai, no s'esborra res.

Com funciona (`src/ardmx_media/usb.py`):
- Troba la primera partició USB amb FAT32, exFAT, NTFS o ext4 (`lsblk`), la munta a `/run/ardmx-media-usb`, fa la feina, fa `sync` i la desmunta. Res a `/etc/fstab`.
- `pla_carrega()` i `pla_desa()` fan el pla sense tocar res (per dins, `planifica()`); `executa_pla()` el fa. L'execució torna a calcular el pla, per si el llapis ha canviat entre els dos passos.
- La feina va en un fil a part, amb prioritat baixa (nice 19): el bucle continua llegint el DMX.
- Cada fitxer s'escriu amb un nom temporal (`.nom.ardmx-tmp`), es desa al disc (`fsync`) i després es canvia pel definitiu. Un tall de corrent a mitja còpia deixa el fitxer vell o el nou, mai un de mig copiat. Els temporals que hagin quedat s'esborren a la còpia següent.
- A la Pi es deixen sempre 64 MB lliures. Els fitxers carregats són de l'usuari `xavier`, perquè `scp` els pugui continuar sobreescrivint.
- Ordres de la capa: `usb [copia]`, `usb desa [copia]` i `usb_estat` (progrés). Amb `--json`, la resposta crua.
- Proves automàtiques: `tests/test_usb.py` (29) i `tests/test_ordres.py` (arguments de `usb`). 181 proves al PC, totes correctes.
  - Càrrega: sense `ardmx-media/`; carpetes a l'arrel; `ardmx-media/` sense carpetes; res de fora d'`ardmx-media/`; les regles de comparació (també mateix nom i mida amb contingut diferent); un llapis amb menys fitxers que la Pi; sense la carpeta `efectes`; treure el llapis a mitja còpia; el llapis que desapareix abans d'esborrar; sense espai.
  - Còpia de seguretat: llapis buit (crea `ardmx-media/`); el pla no toca res; mirall que no toca la resta del llapis ni `LLEGEIX-ARDMX.txt`; fitxers sense número; idèntic i contingut diferent; treure el llapis a mitja còpia; sense espai; fitxer de més de 4 GB en FAT32 (i bé en exFAT); majúscules en FAT.
- Compte: una carpeta **buida** dins `ardmx-media/` del llapis buida la mateixa carpeta de la Pi en carregar (és el mirall). El pla ho mostra abans.

Proves reals al llapis: les fa l'usuari. Per indicació seva, no s'executa cap pas que esborri.

**Validat per l'usuari el 22/12/2026** (etiqueta `pas9b-validat`): còpia de seguretat (`usb desa`), càrrega en mirall des d'`ardmx-media/` i el bucle de l'efecte amb el canal 12 a 255, tot correcte.

## Reinicis del servei: «mpv no ha creat el sòcol IPC» (22/12/2026, arreglat, pendent de validar)

- Símptoma: cada cop que es reiniciava el servei (sobretot en desplegar), el primer `mpv` de la pantalla no creava el sòcol IPC i systemd tornava a arrencar el servei: uns 9 s sense control. En arrencar la Pi no passava.
- Causa: el programa esperava el sòcol com a molt 5 s. L'`mpv` el crea als 0,04 s del seu propi rellotge, però abans ha de carregar 227 biblioteques. La Zero 2W té 416 MB i els quatre `mpv` n'ocupen la major part, amb 80-110 MB a l'intercanvi. Amb la memòria cau buida, aquesta càrrega s'allarga. Mesures des que neix l'`mpv` fins al sòcol:
  - reinici normal: 1,1-1,9 s;
  - amb la memòria cau buidada: 1,9-3,6 s;
  - després d'un `apt-get update`: 2,3-4,6 s.
  `install.sh` executava `apt-get update` i `apt-get install` a cada desplegament, amb el servei en marxa: per això fallava sobretot en desplegar.
- Arranjament:
  - `reproductor.py`: espera el sòcol fins a 20 s mentre l'`mpv` sigui viu (si surt, es detecta de seguida) i anota un avís al registre si triga més de 3 s.
  - `install.sh`: només executa `apt-get` si falta algun paquet.
- Comprovat a la Pi: 8 reinicis seguits i 3 més després d'un `apt-get update`, sense cap fallada. Totes 11 arrencades a la primera, i en el pitjor cas el sòcol ha trigat 4,6 s. 3 proves noves a `tests/test_reproductor.py` (`ProvesSocolLent`, només a la Pi perquè necessiten un sòcol Unix).
- Si es volgués més marge de memòria: `--load-scripts=no` als quatre `mpv` (no fem servir cap script Lua). No s'ha fet.

## Pas 3 (v1 final): adreça 451 (validat el 22/12/2026)

- Adreça per defecte 451 a `config.py` (valor per defecte i de reserva), a la `config.ini` de fàbrica d'`install.sh`, a `pi-config/config.ini` i a l'especificació.
- La Pi ja és a 451 (`ardmx-media-ctl adreca 451`): el monitor mostra els canals 451–462.
- Comprovat amb l'ARDMX als canals 451–462: 40 trames/s, 0 errors; el monitor mostra els 12 canals i el mòdul reprodueix vídeo 1, música 1 i tro en bucle. Validat per l'usuari a la pantalla i als altaveus (el volum de l'efecte a 136 és cosa de la programació de l'ARDMX). Etiqueta `adreca451-validat`.

## Memòria i intercanvi (22/12/2026, mesura)

- L'intercanvi **no és a la targeta**: és `zram0` (415 MB a la RAM, zstd). En repòs: 81 MB d'intercanvi comprimits en 19 MB de RAM (~4:1).
- `rpi-swap` hi afegeix un fitxer de reserva a la targeta (`/var/swap`, 415 MB, per `/dev/loop0`) on `rpi-zram-writeback.timer` escriu les pàgines inactives. Encara no hi ha escrit res, però amb la protecció de només lectura no hi pot ser.
- **Amb càrrega** (vídeo 1080p en bucle, música, tro en bucle; 22/12/2026): disponible 100–104 MB, lliure 80–87 MB, memòria cau 55 MB; intercanvi zram 88 MB (18 MB de RAM). PSS: pantalla 85 MB, efectes 25, so-a 14, so-b 2. CPU de l'mpv de pantalla 150–285 %; temperatura 62,8 °C; `throttled=0x0`. Moviment d'intercanvi baix (ràfegues de ~8 MB), ~6 fallades majors/s; `kswapd0` puntualment al 80 %.
- **Pendent (23/12/2026): prova de pitjor cas** abans del pas 4. Cicle de dues escenes a l'ARDMX, 15 s cadascuna, uns 6 min: A = visual 1, àudio 1, efecte 1; B = visual 2, àudio 3, efecte 4; fosos d'imatge i àudio a 102 (4 s), modes a 0, brillantor i volums a 255. Mesura amb `sudo python3 /var/tmp/pitjor_cas.py 360` (còpia a `eines-proves/pitjor_cas.py`): memòria disponible mínima, CPU de `kswapd0`, imatges perdudes de l'`mpv` de la pantalla. Referència sense canvis d'escena: 2 imatges perdudes en 6 s.
- **Resultat de la prova de pitjor cas (23/12/2026, 360 s, 24 canvis d'escena):** memòria disponible mínima 70 MB (lliure 77 MB), intercanvi zram fins a 186 MB (entrades 72 MB, sortides 96 MB), 190 fallades majors/s; `kswapd0` màxim 101 %, mitjana 2,2 %. L'`mpv` de la pantalla ha perdut 428 imatges a la sortida (0 al descodificador; 2 en 6 s sense canvis). L'efecte salta a cada canvi d'escena, també d'1 a 4 directament.
  - **Trames DMX desplaçades:** 5 trames en 6 min amb els valors corris (p. ex. `[102, 255, 1, 0, …]` o tot a 0). La UART registra `input overrun` (57 des de l'arrencada, 3–5 per minut amb vídeo i so): es perden bytes i la trama arriba més curta. El filtre de 3 trames protegeix visual, àudio, efecte i modes, però brillantor i volums s'apliquen de seguida (possible parpelleig d'una trama).
  - **Transicions de l'ARDMX:** en entrar a les escenes 1 i 4, els canals 456 i 460 baixen o pugen de mica en mica (3→2→1, 1→2→3, ~0,9 s per valor) en lloc de saltar; el visual canvia ~3 s tard. La música fa un fos cap a l'àudio 2, que no existeix (silenci), abans de l'àudio final: és el «salt» en tornar a començar el cicle.
- **Validat per l'usuari el 23/12/2026 (etiqueta `pas10-fosos-validat`):** fosos d'imatge, descart de trames curtes i escenes de l'ARDMX amb «Salt».
- **Fosos d'imatge arreglats (23/12/2026, `e9b4eb3`):** negre ferm 0,1 s, canvi de fitxer, espera en negre fins a la primera imatge (avisos `file-loaded` i `playback-restart` de l'`mpv`, màxim 3 s) i pujada; brillantor com a molt cada 33 ms; lectura UART de 512 bytes. Cada fos deixa una línia «Fos d'imatge …» al registre. Repetició del cicle: l'usuari el veu «molt millor». Dades: fos de 4,0–4,7 s, 70–84 passos (16,5–18,3/s comptant el negre; ~20/s a les rampes), espera de la primera imatge 0,34–0,55 s, 6–29 imatges perdudes per fos. L'ARDMX encara fa passos intermedis en entrar a les escenes 1 i 4 (registre: «Àudio 2 inexistent», «Efecte 2/3 inexistent»).
- **ARDMX amb «Salt» a 451, 456 i 460 de totes les escenes (23/12/2026):** cap valor intermedi ni silenci de música en 5 min (només 1/1 i 3/4).
- **Prioritat de temps real al lector DMX (provat i descartat):** amb `chrt -f 10` al procés del servei, 40 overruns (30 sense) i 1079 imatges perdudes (566 sense), i un cop l'`mpv` no va respondre a temps. Els overruns són del maquinari de la UART (latència d'interrupció), no del programa.
- **Trames curtes descartades i fos a ~30 passos/s (`6784626`):** `LectorDMX` aprèn la llargada habitual (3 trames seguides) i descarta les més curtes. Bucle de 384 bytes i brillantor cada 30 ms. Mesura de 5 min (amb dissipador): 41 trames descartades i cap valor corregut al registre de canals; 45 overruns (inofensius ara); fosos de 4,5–5,0 s amb 101–109 passos (~22/s comptant el negre, ~26/s a les rampes), espera de la primera imatge 0,43–0,81 s, 0–35 imatges perdudes per fos (690 en total); memòria disponible mínima 66 MB; temperatura màxima 55,8 °C, `throttled=0x0` abans i després. L'usuari havia vist pampallugues d'imatge abans d'aquest canvi (trames desordenades amb la brillantor aplicada de seguida); després, ja no.
- **Pas 4 en curs (23/12/2026, `f0809e1`).** Còpies: `/boot/firmware/{cmdline.txt,initramfs8,initramfs_2712}.ardmx-backup-before-pas4`, `/etc/fstab.ardmx-backup-before-pas4`, `/etc/rpi/swap.conf.ardmx-backup-before-pas4` i `pi-config/pas4/`.
  - Fet: `overlayroot` instal·lat (initramfs regenerat: 12,4 MB, abans 16,5 MB, porta `scripts/init-bottom/overlayroot`); `Mechanism=zram` (`/var/swap` esborrat sol en arrencar, sense temporitzador de writeback); registre en memòria limitat a 16 MB; temporitzadors `apt-daily`, `apt-daily-upgrade` i `man-db` desactivats; `/boot/firmware` `ro` a `fstab`; `overlayroot=tmpfs:recurse=0` a `cmdline.txt`. Arrenca bé: `/` és `overlay` (inferior `mmcblk0p2` `ro`, superior `tmpfs`), `/data`, `/srv/ardmx-media` i `/etc/ardmx-media` `rw`, `/boot/firmware` `ro`. Un fitxer creat a `/etc` queda a la memòria (pendent de comprovar que desapareix en reiniciar).
  - **Pitjor cas amb la protecció (5 min): memòria disponible mínima 27 MB** (sense protecció, en mesures anteriors: 70, 52, 31 amb temps real, 66). Aturat aquí per la condició de l'usuari (< 50 MB). La part superior de l'`overlay` només ocupa 1,5 MB; la resta de xifres: intercanvi màxim 139 MB, 63 fallades majors/s, 668 imatges perdudes, fosos de 4,4–4,7 s amb ~23 passos/s, 8 overruns, temperatura màxima 55,8 °C, `throttled=0x0`. Entre fosos, disponible ~80 MB.
- **Proves de memòria amb la protecció activa (23/12/2026), totes temporals:**
  - 15 min tal com està (`vm.swappiness=60`): mínim **20 MB**, 1833 imatges perdudes.
  - 15 min amb `vm.swappiness=180`: mínim 22 MB, 1966 perdudes. No ajuda; tornat a 60.
  - A, 10 min amb `MALLOC_ARENA_MAX=2` (l'`mpv` de la pantalla tenia 5 arenes de malloc d'11–13 MB): mínim **31 MB**, 1327 perdudes (968 en fosos), intercanvi molt menor (2,5 fallades majors/s).
  - B, 10 min amb `--vd-lavc-threads=3`: mínim 38 MB, però 1515 perdudes, 853 fora dels fosos (vídeo amb salts). Descartat.
  - Cap no arriba als 50 MB. Desfet tot: el servei torna a la configuració desplegada. Cap OOM al registre.
  - CMA: 256 MB reservats (reutilitzables per pàgines movibles), 74 MB lliures amb el vídeo en marxa.
- **Decisió de l'usuari (24/12/2026): opció 1 amb A.** `MALLOC_ARENA_MAX=2` a `ardmx-media.service` (l'hereten els `mpv`), registre a 8 MB i `dpkg-db-backup.timer` desactivat (`7f5faa9`).
  - **On és la memòria:** amb 7 h de protecció, la capa superior de l'overlay feia 2,1 MB (còpies diàries del dpkg 1,3 MB, registres de `cloud-init`, fitxers del servei i de proves) i el registre 5 MB (80 % del servei: línia d'estat cada 10 s i una per fos). `cloud-init` s'executa a cada arrencada i escriu registres, però configura la xarxa: no s'ha tocat (Wi-Fi i SSH).
  - **Comparació justa** (15 min just després de reiniciar, amb A): sense protecció mínim 35 MB; amb protecció 24 MB (overlay 1,8 MB, registre 1,6 MB, slab +1,5 MB). Imatges perdudes 2001 i 1989. Les mesures d'abans (66 i 20 MB) no eren comparables: d'una mesura a l'altra amb la mateixa configuració el mínim varia entre 20 i 38 MB.
  - **Prova de 8 hores** en marxa des del 24/12/2026 a les 01:10 (`ardmx-prova-llarga.service`, eina `eines-proves/prova-llarga.sh`), resultat a `/data/ardmx-media/proves/prova-llarga.log`.
- **Prova de 8 hores (24/12/2026, 01:10–09:10, protecció activa, cicle de pitjor cas): estable.** Memòria disponible mínima per mitja hora 19–23 MB (34 la primera mitja hora) i sense tendència a baixar; overlay 1–2 MB, constant; intercanvi 81–87 MB; registre de 2,6 a 7,6 MB (~0,6 MB/h, amb el límit de 8 MB); 120 fosos per mitja hora; temperatura màxima 51–52 °C; `throttled=0x0`; cap reinici del servei. Registre a `pi-config/pas4/prova-llarga-8h.log`; esborrat de `/data` (la unitat `ardmx-prova-llarga` era temporal).
  - La Pi es va reiniciar després de la prova (cap a les 13:20; amb el registre en memòria no en queda rastre). En arrencar, el rellotge marcava 00:52 fins a sincronitzar-se per la xarxa: amb la protecció, `fake-hwclock` no pot desar l'hora.
- **Línia d'estat del registre (`44c806d`):** només quan canvien els valors dels canals, la pantalla o l'adreça, o com a molt cada 5 minuts (abans cada 10 s, ~1 MB/h).
- **Proves del pas 4 amb la protecció activa (24/12/2026):**
  - Desplegament amb `desplega.sh`: desactiva, reinicia, instal·la, activa i reinicia, en ~2 min. Codi desplegat igual que el del PC.
  - Un fitxer creat a `/etc` i un a `/home/xavier` desapareixen en reiniciar. `ardmx-media-ctl adreca 452` es conserva després de reiniciar (és a `/data`); tornat a 451.
  - Llapis: els plans de càrrega i de còpia de seguretat funcionen («9 idèntic») i el llapis queda desmuntat. Les còpies de debò les fa l'usuari.
- **Prova dels 20 talls de corrent:** eina `eines-proves/talls-corrent.sh` (des del PC). Provada sense talls: comprovació inicial correcta (primera trama DMX als 32,6 s d'arrencar, fsck de `/data` net).
- Pla de la protecció de només lectura (explicat a l'usuari, pendent del seu «endavant»): només zram; `overlayroot=tmpfs:recurse=0` (sense `recurse=0`, `/data` també quedaria en memòria); `/boot/firmware` `ro` a `fstab`; registre en memòria (16 MB) o a `/data`, a decidir; proves i 20 talls de corrent.
- Pla per al pas 4: `/etc/rpi/swap.conf` amb `[Main] Mechanism=zram` (només zram, sense fitxer ni temporitzador) i esborrar `/var/swap`, amb còpia de seguretat i permís abans.

## Arrencada: negre fins al DMX i carta als 5 s sense DMX (22/12/2026, comprovat)

- Símptoma (prova de l'usuari): en reiniciar el servei amb DMX connectat, la carta sortia un moment als ~7 s i la imatge tornava als ~10 s.
- Causa: l'`mpv` de la pantalla arrencava amb `carta.png` com a fitxer inicial i la mostrava tan bon punt tenia la sortida de vídeo. A més, abans de la primera trama el programa demanava la carta sense esperar els 5 s. I el DMX no es començava a llegir fins que s'havien engegat, un per un, els tres `mpv` de so.
- Arranjament (decisió de l'usuari):
  - L'`mpv` de la pantalla arrenca amb la imatge negra.
  - A l'arrencada, la pantalla queda negra fins que arriba DMX (llavors, la imatge que toca) o fins que passen 5 s (`carta_sense_dmx`; 5 si és 0) des que el lector DMX és a punt sense rebre res (llavors, la carta).
  - Els quatre `mpv` s'engeguen alhora i després s'esperen.
  - Registre: «Lector DMX a punt» i «Primera trama DMX».
  - L'avís del sòcol lent només surt si ha calgut esperar de debò.
- `--load-scripts=no` als quatre `mpv` (no es fa servir cap script Lua): uns 9 MB menys (PSS dels quatre `mpv`: de 122,6 a 113,7 MB).
- Comprovat amb DMX:
  - 8 reinicis del servei: cap carta. Primera trama entre 7,4 i 10,2 s després del reinici (abans, la imatge als ~10 s).
  - Un reinici de la Pi: primera trama als 33 s d'engegar, sense carta. En aquest reinici, l'`mpv` ha trigat 5,7 s a crear el sòcol: amb el límit antic de 5 s també hauria fallat.
- Per què no és més ràpid: el temps que queda és de l'`mpv` de la pantalla, en crear el dispositiu gràfic. Mesa hi carrega `libLLVM` (117 MB), `libgallium` (49 MB) i `libz3` (26 MB): 3,5 s dins del servei i 0,7 s a mà, perquè amb la memòria justa se n'han de tornar a llegir moltes pàgines de la targeta. Es pot millorar amb més memòria lliure (pas 4: zram).
- Comprovat sense DMX: 6 reinicis del servei i un de la Pi. La carta surt sempre 5,0 s després de «Lector DMX a punt» (5,00–5,03 s), sense errors ni reinicis per fallada. En un dels reinicis l'usuari va tornar a connectar el DMX: la carta va passar al vídeo 1, com toca.

## Pas 9a: partició de dades a `/data` (21/12/2026, validat)

Fet amb el vistiplau de l'usuari, després de la prova del convertidor i de la imatge verificada de la targeta.

**Particions** (identificador del disc `315f8664`, sense canvis: `cmdline.txt` i `fstab` continuen trobant el sistema):

| Partició | Inici (sector) | Mida | Contingut |
|---|---|---|---|
| `mmcblk0p1` | 16384 | 512 MiB | `bootfs` (vfat), sense canvis |
| `mmcblk0p2` | 1064960 | **6 GiB** (abans 13,9 GiB) | `rootfs` (ext4), 3,2 GB ocupats, 2,5 GB lliures |
| `mmcblk0p3` | 13647872 | **7,9 GiB** | `ardmx-dades` (ext4), muntada a `/data` |

**Com s'ha fet:** un script d'initramfs d'un sol ús (`pi-config/pas9/ardmx_particions` i `hook-ardmx-particions`) que només actuava amb la marca `ardmx_particions` a `cmdline.txt`. Abans de muntar l'arrel: comprova la taula de particions, `e2fsck -f -y`, `e2fsck -f -n` (ha de donar 0), `resize2fs -f` a 6 GiB, i `sfdisk` amb la taula nova. Registres a la Pi: `/var/tmp/ardmx-particions-intent1.log` i `-intent2.log`.
- Intent 1: `resize2fs` es nega («Please run e2fsck -f first») perquè, sense rellotge amb pila, la data de la revisió queda abans de l'últim muntatge. No es toca res. Solució: la segona revisió amb `-n` i `resize2fs -f`.
- Intent 2: reducció i taula nova correctes (25 s més d'arrencada). El `mke2fs` de l'initramfs és el de BusyBox (no accepta `-t ext4`): la partició 3 es formata després amb el sistema en marxa (`mkfs.ext4 -L ardmx-dades`).
- Després: marca treta de `cmdline.txt` (idèntic a la còpia), script i *hook* esborrats, `initramfs8` original restaurat. `initramfs_2712` (només Pi 5, no s'usa) queda regenerat amb `MODULES=dep`.
- Còpies de seguretat d'abans: a la Pi, `/boot/firmware/{cmdline.txt,config.txt,initramfs8,particions}.ardmx-backup-before-pas9` i `/etc/fstab.ardmx-backup-before-pas9`; al repositori, `pi-config/pas9/*.before-pas9`.

**Dades a `/data`** (rutes de sempre amb muntatges *bind*, sense canviar el codi):

```
PARTUUID=315f8664-03  /data  ext4  defaults,noatime,nofail,x-systemd.device-timeout=10s  0  2
/data/ardmx-media/continguts  /srv/ardmx-media  none  bind,nofail,x-systemd.requires-mounts-for=/data  0  0
/data/ardmx-media/config      /etc/ardmx-media  none  bind,nofail,x-systemd.requires-mounts-for=/data  0  0
```

- Continguts (8 fitxers, comprovats amb `md5sum`) a `/data/ardmx-media/continguts/{visual,audio,efectes}`; `config.ini` a `/data/ardmx-media/config/`. Tot es continua copiant a `/srv/ardmx-media/...` com sempre.
- Al sistema queden `/srv/ardmx-media/{visual,audio,efectes}` buides i una còpia de `config.ini` a `/etc/ardmx-media` (amagades pel *bind*): si `/data` no es muntés, el servei arrenca igualment, sense continguts (carta) i amb aquesta configuració de reserva.
- `ardmx-media.service` té `Wants=` i `After=` dels tres muntatges. En arrencar: muntatges als 14,4 s, servei als 20,8 s.
- Comprovat: després d'un reinici, els tres muntatges, el servei i el DMX bé; `ardmx-media-ctl continguts` llista els fitxers de `/data`; `ardmx-media-ctl adreca 1` desa `config.ini` a `/data`.
- `fstab` nou a `pi-config/pas9/fstab.after-pas9`.

**Validat per l'usuari (21/12/2026):** els dos vídeos i la foto, la música i els efectes funcionen com abans. Canvi d'adreça a 13 amb `ardmx-media-ctl`, tall de corrent del convertidor: en tornar, l'adreça continua sent 13 (desada a `/data`), i després torna a 1. Els tres muntatges, bé després del tall.
- Un efecte en mode «un cop» agafa el volum del canal 11 en el moment de disparar-se: si el canal 10 arriba abans que el volum, un efecte curt (el doble bip, 0,6 s) sona a volum 0. No és cap error.

**Com desfer-ho:** restaurar la imatge verificada `C:\ARDMX\imatges_sd\ardmx-sd-2026-12-21.img` (torna la targeta a l'estat d'abans del pas 9). Sense imatge: copiar els continguts de `/data` a `/srv/ardmx-media` i `config.ini` a `/etc/ardmx-media`, i treure les tres línies de `fstab` (o restaurar `/etc/fstab.ardmx-backup-before-pas9`); la partició 3 pot quedar sense fer servir.

**Pendent del pas 9:** la protecció de només lectura (al final del projecte; cal comprovar llavors que `/data` continua sent d'escriptura) i la prova final de 20 talls de corrent amb tota la càrrega.

## Pas 9: pla aprovat (21/12/2026)

L'usuari ha autoritzat el pas 9 tal com es va proposar, però **no s'ha de començar fins que doni el vistiplau**, quan s'hagin fet abans aquestes dues coses (fetes el 21/12/2026):

1. **Prova del convertidor de 12 V a 5 V** (alimentació definitiva de l'espectacle, entrada pels pins 2 = +5 V i 6 = GND, res al connector `PWR`). Després, prova de càrrega de 10 minuts (vídeo 1080p, dues músiques i un efecte) amb registre de voltatge (`vcgencmd get_throttled`) i temperatura, i comprovació del soroll de fons.
   - **Fet el 21/12/2026:** prova de 10 minuts amb el convertidor de 12 V a 5 V (vídeo 1080p, dues músiques i el llamp alhora): 550 mostres, **cap caiguda de voltatge** (`throttled=0x0` sempre), temperatura màxima 65,5 °C, memòria lliure mínima 87 MB, càrrega 5–7. La Pi no s'ha reiniciat (11 min en marxa en acabar). Soroll de fons: **cap**, segons l'usuari, ni amb música ni en silenci. El convertidor de 12 V a 5 V queda com a alimentació de l'espectacle.
2. **Imatge sencera de la targeta** feta per l'usuari al PC amb Win32 Disk Imager (procediment a sota).

Pla aprovat:

- Reduir la partició del sistema (`mmcblk0p2`, ara 13,9 GB, 3,2 GB ocupats) a uns 6 GB en una sola arrencada, abans de muntar-la, i crear una partició de dades (`/data`, uns 8 GB) amb la resta. Còpia de seguretat prèvia de `cmdline.txt`, `config.txt` i `/etc/fstab`, a la Pi i a `pi-config/`.
- Moure-hi continguts, `config.ini`, carta i memòria cau; les rutes de sempre (`/srv/ardmx-media`, `/etc/ardmx-media`) hi apuntaran.
- La **protecció de només lectura (overlay)** s'activarà **al final del projecte**, no ara.
- Prova final: 20 talls de corrent amb tota la càrrega.

### Imatge feta (21/12/2026)

- Fitxer: `C:\ARDMX\imatges_sd\ardmx-sd-2026-12-21.img` (15 489 564 672 bytes, targeta sencera), SHA256 a `ardmx-sd-2026-12-21.img.sha256`: `ec968614436dcc0a27866b3f072f6ce9e46021a47fff0d034afc75300c387630`.
- Comprovada: taula de particions amb l'identificador `315f8664` (el de `cmdline.txt`), `bootfs` de 512 MB i `rootfs` ext4 de 14 252 MB amb el superbloc correcte.
- Win32 Disk Imager 1.0 es tanca en obrir-se en aquest PC (error `0xc00000fd`) i USBImager no mostra el botó de llegir. La imatge s'ha fet amb `C:\ARDMX\imatges_sd\llegir_targeta.ps1` (PowerShell com a administrador, només llegeix `\\.\PhysicalDrive4`, i comprova que sigui un disc USB de menys de 64 GB).
- **Verificada** amb un altre lector (`Generic- Multi-Card`), sense cap desconnexió: la targeta, llegida de nou sencera, dona el mateix SHA256 que la imatge (`C:\ARDMX\imatges_sd\verificar_targeta.ps1`).
- El lector de targetes es desconnecta uns instants de tant en tant (7 vegades en 14 min, també en un port del darrere): l'script torna a obrir la targeta i continua des del mateix punt. Per restaurar, millor amb un altre lector.

### Llapis USB per OTG (21/12/2026)

Prova només de detecció: no s'ha tocat cap configuració ni s'ha muntat el llapis.

- Connexió: cable OTG (micro-USB al port de dades de la Pi, USB-A al llapis). El mode amfitrió (`dtoverlay=dwc2,dr_mode=host`) ja venia a la configuració original de la targeta.
- Detecció: el kernel el veu en arrencar i en cada connexió en calent, en ~1 s (`usb-storage`, `/dev/sda`, 8 GB, «General USB Flash Disk», `8644:8003`). `lsblk`: una partició `sda1` **FAT32** (`vfat`, etiqueta «DISC USB»).
- No es munta sol (no hi ha `udisks2` ni cap regla udev): l'haurà de muntar el servei quan fem la funció de copiar.
- Tensió: amb el vídeo 1080p amb so en marxa, 4 desconnexions i 4 connexions en 1 minut. 266 mesures de `vcgencmd get_throttled` cada 0,5 s, totes `0x0`; temperatura màxima 58 °C. El vídeo i el so no han fet cap salt (comprovat per l'usuari). Alimentació: convertidor de 12 V a 5 V.
- La funció de copiar continguts del llapis es farà després del pas 9, perquè els fitxers han d'anar a `/data`.

### Imatge de la targeta amb Win32 Disk Imager

Fer-la quan la Pi estigui en l'estat bo que es vol guardar (després de la prova de càrrega i just abans del pas 9).

1. Apagar bé la Pi: `ssh xavier@192.168.1.105 "sudo poweroff"`. Esperar que la llum verda quedi apagada del tot (uns 10 s més) i llavors treure l'alimentació. No treure mai la targeta amb la Pi engegada.
2. Posar la targeta al PC. Windows mostra `bootfs` (p. ex. F:) i una altra unitat que no sap llegir: si proposa formatar-la, **Cancel·lar**.
3. Win32 Disk Imager (com a administrador): a *Image File*, una ruta **fora del repositori** amb uns 15 GB lliures, p. ex. `C:\ARDMX\imatges_sd\ardmx-sd-2026-12-21.img`. A *Device*, la lletra de `bootfs`. Botó **Read**. Llegeix tota la targeta (14,4 GB), no només la partició: triga uns minuts.
4. Opcional: marcar *Hash* (SHA256) abans de llegir i desar el valor al costat de la imatge.
5. Expulsar la targeta («Expulsar USB Storage») i tornar-la a la Pi.

**Restaurar-la** (si el pas 9 sortís malament): targeta al PC, Win32 Disk Imager, triar el fitxer `.img`, *Device* = la lletra de la targeta, botó **Write**. Esborra tota la targeta i la deixa exactament com quan es va fer la imatge. La targeta de destinació ha de ser **igual o més gran** (14,4 GB reals): una targeta d'una altra marca que també digui «16 GB» pot ser una mica més petita i no hi cabria.

### Protecció de només lectura i desplegaments (preparat, no activat)

- `ardmx-media-proteccio estat` diu si la protecció és activa ara i a la propera arrencada. `sudo ardmx-media-proteccio activa` o `desactiva` la canvien per a la propera arrencada (fan servir `raspi-config nonint enable_overlayfs` / `disable_overlayfs`, que només afegeixen o treuen `overlayroot=tmpfs` de `cmdline.txt`), amb còpia prèvia a `/boot/firmware/cmdline.txt.ardmx-backup-before-proteccio`. No reinicien.
- `./desplega.sh` (des del PC, amb Git Bash) desplega el commit actual i executa `install.sh`. Si la protecció és activa: la desactiva, reinicia, instal·la, la torna a activar i reinicia, i comprova que ha quedat activa. Si no ho és, és un desplegament normal. Fa servir `192.168.1.105` i, si no respon, `ardmxvideo.local` (o la variable `ARDMX_PI`).
- Provat el 21/12 amb la protecció inactiva: desplegament normal correcte, servei actiu, `ara: inactiva`.
- Amb la protecció activa, tot el que s'escrigui fora de la partició de dades es perd en reiniciar (també `ardmx-media-ctl adreca` mentre la configuració sigui a `/etc`): per això s'activarà després de la partició de dades.
- Desfer la protecció sense SSH: treure la targeta i, a `bootfs`, esborrar `overlayroot=tmpfs ` de l'inici de `cmdline.txt` (o copiar-hi `cmdline.txt.ardmx-backup-before-proteccio`).

## Pas 8: capa d'ordres i `ardmx-media-ctl` (21/12/2026)

Desplegat a la Pi (commits `cc88152` i següents) i **validat per l'usuari el 21/12/2026** (etiqueta `pas8-validat`).

Proves de l'usuari, totes correctes: `continguts`; `identifica` (bips, carta amb l'adreça, tornada al DMX); `prova visual 1` i `atura`; `prova audio 2` aturada sola als 30 s; `prova efecte 3` amb el Visual a 0; `adreca 13` amb el DMX en marxa (obeeix els canals 13–24 sense reiniciar-se) i `adreca 1`.

- Decisions de l'usuari (21/12/2026):
  - Prova d'un visual o d'un àudio: en bucle fins a `atura`, amb un màxim de 30 s (per si l'app es desconnecta). Un efecte de prova sona un cop.
  - Durant la prova, brillantor i volum sencers.
  - La prova passa per davant del DMX només a la seva capa; les altres continuen amb el DMX.
  - «Identifica't»: 10 s de carta amb l'adreça DMX ben gran i silenci, amb tres bips curts pel DAC al principi. Després torna el DMX, amb el vídeo i la música tal com siguin en aquell moment (des del principi).
- `ordres.py`: classe `Ordres` (no depèn de qui la crida) amb `versio` (com V64: `{"tipus":"ARDMX_MEDIA","firmware":...,"adreca":...,"canals":12}`), `estat`, `continguts` (llista compacta `[número, nom, tipus, durada]` per capa), `adreca`, `sortida`, `prova`, `atura_prova` i `identifica`. `executa(nom, args)` retorna `{"ok":true,"dades":...}` o `{"ok":false,"error":...}`: el servidor BLE de la v2 només haurà de traduir `!Vxx=valor$` / `!Vxx=?$` a aquestes crides.
- `ServidorOrdres`: sòcol Unix `/run/ardmx-media-ctl/ordres.sock` (0660, grup `sudo`: `xavier` no necessita `sudo`), una ordre JSON per línia. L'atén el bucle principal sense bloqueig: una ordre no endarrereix el DMX.
- L'adreça i la sortida es desen a `config.ini` de manera atòmica i s'apliquen a la volta següent del bucle (la sortida de so canvia en calent als quatre `mpv` amb `audio-device`). L'adreça màxima és 501 (abans s'acceptava fins a 507).
- Les durades es mesuren amb `ffprobe` en un fil a part en arrencar (uns 20–30 s); mentrestant surten com a `?`. `install.sh` instal·la `ffmpeg`.
- La identificació mostra l'adreça amb `osd-overlay` de l'`mpv` i els bips són `/var/lib/ardmx-media/identifica.wav` (generat pel servei).
- `config.ini` continua a `/etc/ardmx-media/`; es mourà a la zona d'escriptura al pas 9 (sistema de només lectura).
- Proves locals: 151 (la del sòcol Unix només s'executa a la Pi: correcta).

## Pas 7: capa de so i efectes (20/12/2026)

Validat per l'usuari el 20/12/2026 (etiqueta `pas7-validat`).

- Fitxers de prova (generats amb `ffmpeg` a la Pi): `audio/01_to_baix.mp3` (220 Hz, 30 s), `audio/02_to_alt.mp3` (660 Hz, 30 s), `efectes/01_bip.wav`, `efectes/02_doble_bip.mp3` i `efectes/03_llamp.mp4` (2,5 s, tres flaixos blancs sobre negre i un tro).
- Decisions de l'usuari (20/12/2026):
  - Efecte `.mp4` a la pantalla (Visual 0) i el Visual passa a un número: el visual surt de seguida i el so de l'efecte **continua** fins al final.
  - La imatge d'un efecte `.mp4` obeeix la brillantor del canal 3.
  - Fos d'àudio **encadenat** (els ambients, per exemple grills → ocells, no han de tenir un silenci al mig): l'actual baixa i el nou puja alhora, cadascun amb la durada sencera del canal 9.
  - En tornar el DMX: la música torna a començar; un efecte en bucle torna a sonar si el canal el manté; un efecte un cop no es repeteix fins que el canal passi per 0.
- Implementació:
  - `so.py`: dos `mpv` només d'àudio (`/run/ardmx-media/so-a.sock` i `so-b.sock`) que s'alternen per al fos encadenat. Els quatre modes reutilitzen `CapaImatge` (el negre és silenci). Si l'àudio canvia a mig fos, el reproductor que s'apagava es reaprofita.
  - `efectes.py`: un `mpv` només d'àudio (`efectes.sock`, `keep-open=no`). Detecció de dispars, un cop / bucle, final de l'efecte per `idle-active` (amb 0,5 s de marge en començar).
  - La imatge d'un efecte `.mp4` la dibuixa l'`mpv` de la pantalla amb `aid=no` (sense so) i `start=` a la posició del so, perquè només un procés pot tenir la pantalla DRM.
  - `reproductor.py`: `ClientMpv` (IPC comú), `ReproductorAudio`, `carregar_efecte`. Els `mpv` de so no fan caure el servei: si un s'atura, es torna a engegar cada 5 s com a màxim.
  - Monitor: línia «So / Efecte».
- Proves locals: 130, totes correctes.
- **Reinicis amb la font de 2 A:** a la prova 7 (vídeo 1080p + música + efecte) la Pi es reiniciava de cop, i després entrava en un cicle de reinicis perquè en arrencar el DMX ho tornava a carregar tot. Reproduït sense el servei (quatre `mpv` a mà). Amb una font més gran, una prova de 10 minuts amb tota la càrrega: cap caiguda de voltatge (`throttled=0x0` en 539 mesures), temperatura estable a ~67 °C, ~120 MB de memòria lliure. La càrrega és alta: el vídeo ~280 % de CPU i cada `mpv` de so ~10–20 %, amb una càrrega mitjana de ~6,5.
- Possible estalvi no aplicat: desactivar els complements de l'`mpv` (`--load-scripts=no`, `--osc=no`, etc.) fa baixar cada `mpv` de so d'un 11 % a un 9 % de CPU i 8 MB de memòria.
- La Pi té el *watchdog* de maquinari actiu (`RuntimeWatchdogSec=1m`, de Raspberry Pi OS).

Proves de l'usuari (20/12/2026), totes correctes: foto amb música en bucle; efectes per sobre de la música sense aturar-la; efecte `.mp4` vist i sentit amb el Visual a 0, i només sentit amb una foto; efecte en bucle aturat en posar el canal a 0; fos encadenat entre les dues músiques sense silenci; vídeo 1080p, música i efecte junts sense talls (amb la font nova); sense DMX, carta i silenci, i en tornar, la música torna a començar.

## Pas 6: tot el so pel DAC PCM5102A (20/12/2026)

Validat per l'usuari el 20/12/2026 (etiqueta `pas6-validat`).

- DAC GY-PCM5102A connectat per l'usuari: VIN → pin 4 (5 V), GND → pin 14, SCK → pin 39 (GND, el DAC genera el rellotge), BCK → pin 12 (GPIO18), LCK → pin 35 (GPIO19), DIN → pin 40 (GPIO21). Pads del darrere: H1L, H2L i H4L a L; H3L (XSMT) a H.
- `config.txt`: `dtoverlay=hifiberry-dac` a `[all]` (amb permís de l'usuari). Còpia de l'anterior: `/boot/firmware/config.txt.ardmx-backup-before-dac` i `pi-config/config.txt.backup-before-dac`. La Pi detecta el DAC com a targeta 0 (`sndrpihifiberry`); l'HDMI passa a ser la targeta 1. El DMX continua per `ttyAMA0`.
- Mescla: `alsa/60-ardmx-media.conf` (instal·lat per `install.sh` a `/etc/alsa/conf.d/`) defineix `ardmx_dac` = `plug` → `dmix` a 48 kHz, S32_LE, amb un buffer de 8192 mostres. Es va triar dmix i no PipeWire perquè el servei corre com a root sense sessió d'usuari. Provat amb dos fluxos alhora (44,1 i 48 kHz, estèreo i mono) sense errors. La prova de tres sons junts es farà al pas 7, quan hi hagi música i efectes.
- L'`mpv` fa servir `--audio-device=alsa/ardmx_dac` amb `sortida = i2s` (valor per defecte nou, també a `install.sh`) i `alsa/default:CARD=vc4hdmi` amb `sortida = hdmi`. El `config.ini` de la Pi s'ha canviat de `hdmi` a `i2s` (còpia: `/etc/ardmx-media/config.ini.ardmx-backup-before-dac`).
- Volum: el PCM5102A no en té; el fa l'`mpv` (canal 5 i fos).
- **Soroll:** amb la Pi alimentada per l'USB de l'ordinador, l'altaveu feia un murmuri constant, també enviant silenci al DAC (no era el rellotge I²S aturat). Sense el jack desapareixia; sense l'HDMI pujava (la massa de la Pi tenia soroll i l'HDMI l'estabilitzava). `vcgencmd get_throttled` = 0x0. Amb la Pi alimentada per una font de paret, el soroll va desaparèixer. **A l'espectacle, font de paret pròpia** (millor l'oficial de 5,1 V i 2,5 A). Si torna a aparèixer amb el projector i l'equip de so, provar un aïllador de massa al jack.

Proves de l'usuari (20/12/2026), totes correctes: música del vídeo 1 pel DAC neta i sense talls; volum del canal 5 fins al silenci; fos del so en canviar de visual (canal 4 a 100); cap espetec en aturar i tornar a començar la música (vídeo → foto → vídeo); sense DMX, la carta i el so s'apaga sense espetecs.

## Pas 5: brillantor, fos d'imatge i volum del vídeo (19/12/2026)

Desplegat a la Pi (commit `f525d03`) i **validat per l'usuari el 20/12/2026** amb l'app ARDMX (etiqueta `pas5-validat`).

- Decisió de l'usuari (19/12): es manté l'especificació, **0 = negre i silenci, 255 = imatge original i volum màxim**, com tots els llums DMX. Per veure i sentir un visual, cal posar la brillantor (canal 3) i el volum del vídeo (canal 5) a 255; es documentarà i més endavant l'app tindrà valors per defecte.
- **Brillantor amb el `contrast` de l'`mpv`** (-100 = negre pur, 0 = imatge original). Provat a la Pi amb el vídeo 1080p i l'usuari mirant la pantalla:
  - A, `contrast`: rampa de 4 s a negre i tornada a 25 canvis/s; l'usuari la va veure suau i el negre pur. CPU de l'`mpv`: 224 % sense canvis, 228–229 % durant la rampa.
  - B, capa negra semitransparent (`overlay-add` d'un píxel escalat): només enfosquia el centre i no arribava al negre. Descartada.
  - Per què el `contrast`: amb `vo=gpu` el multiplica la GPU en el mateix pas que dibuixa la imatge (gairebé sense CPU), multiplica tota la imatge pel mateix factor (una rampa lineal de l'ARDMX es veu lineal) i a -100 és negre pur. Un filtre de vídeo (`lavfi eq`) aniria per CPU, que ja és al límit amb el 1080p.
- **Volum del vídeo** amb la propietat `volume` (0–100; l'`mpv` hi aplica una corba cúbica).
- **Fos d'imatge** (`FosImatge` a `imatge.py`): en canviar de visual amb el canal 4 > 0, fos a negre de l'actual (imatge i so) en la meitat de la durada, canvi de fitxer i fos d'entrada del nou en l'altra meitat. Del negre a un fitxer només hi ha fos d'entrada, i d'un fitxer al negre només fos a negre. Si el visual torna a canviar durant el fos, continua des del nivell on era. La carta (sense DMX) i un fos a 0 són canvis directes. Els canvis de mode no fan fos.
- `main.py`: brillantor i volum = canal × factor del fos. La brillantor s'envia abans de carregar el fitxer nou, perquè no aparegui de cop. Només s'envien ordres quan el valor canvia (més de 1/1000). La carta es veu sempre sencera i en silenci.
- Proves locals: 88, totes correctes.

Proves de l'usuari (20/12/2026), totes correctes:
1. Vídeo 1 amb brillantor i volum a 255.
2. Rampa del canal 3 (brillantor): fluida i a 0 negre pur.
3. Canal 5 (volum del vídeo): el volum varia i a 0 és silenci.
4. Canal 4 a 100 i visual 1 → 2: fos a negre i entrada en ~2 s cadascun.
5. Canal 4 a 100 i visual → 0: fos a negre.
6. Canal 4 a 100 i visual 0 → 3: l'estrella puja des de negre.
7. Canal 4 a 0: canvi directe.
8. Sense DMX: la carta als 5 s, sencera i sense so; en tornar el DMX, torna el visual.

Incidència durant les proves: al principi el vídeo no sonava. El monitor havia entrat en repòs i la Pi no en tenia l'EDID; sense EDID (ELD), el driver HDMI refusa obrir l'àudio (`couldn't open play stream: Unknown error 524`). Tornar a connectar el cable va recuperar l'ELD, però l'àudio no va sonar fins que es va reiniciar la Pi amb el monitor encès. És una limitació de l'àudio per HDMI amb aquest monitor; desapareix al pas 6, amb el so pel DAC.

## Franges negres amb el monitor apagat (19/12/2026)

Problema (trobat per l'usuari en provar el pas 4): de vegades la imatge sortia amb franges negres a dalt i a baix, i més ampla. Després d'un reinici de la Pi amb el monitor encès es veia bé.

- Causa: el monitor Samsung, quan es queda uns segons sense senyal (per exemple, quan el servei es reinicia i l'`mpv` s'atura), entra en repòs i deixa de donar l'EDID (`/sys/class/drm/card0-HDMI-A-1/edid` = 0 bytes). Sense EDID, el mode 1920×1080 de `video=HDMI-A-1:1920x1080@60D` el kernel el calcula amb GTF (172,8 MHz) i el vc4 de la Zero 2W el rebutja (`User-defined mode not supported`). Només queda 1024×768 com a mode preferit: l'`mpv` hi dibuixa la imatge amb franges i el monitor l'estira a 16:9.
- Pot passar en un espectacle si el projector s'engega després de la Pi o si el servei es reinicia.
- Solució (autoritzada per l'usuari el 19/12):
  - `cmdline.txt`: `video=HDMI-A-1:1920x1080MR@60D` (CVT amb blanking reduït, 138,5 MHz, 59,98 Hz), que la Zero 2W sí que admet. Cal la `M`: amb `R` sol, el kernel continua fent servir GTF. Còpia prèvia: `/boot/firmware/cmdline.txt.ardmx-backup-before-rb` i `pi-config/cmdline.txt.backup-before-rb`.
  - `reproductor.py`: l'`mpv` arrenca amb `--drm-mode=1920x1080`. Si en 15 s no té la sortida de vídeo configurada (`vo-configured`), es torna a engegar sense `--drm-mode`, perquè la pantalla no quedi mai sense control. Al registre: `Sortida de vídeo: 1920x1080`.
  - Amb el monitor encès no canvia res: el primer mode 1920×1080 de la llista és el de l'EDID del monitor.
- Comprovat: amb l'EDID a 0 bytes, el reinici del servei dona `Sortida de vídeo: 1920x1080`. L'usuari ho ha confirmat a la pantalla (19/12): monitor apagat, reinici del servei (`Sortida de vídeo: 1920x1080` amb l'EDID a 0 bytes), monitor encès i imatge correcta sense franges. Falta provar el projector de l'espectacle amb aquest mode.

## Pas 4: capa d'imatge amb els 4 modes (19/12/2026)

Desplegat a la Pi (commit `e27ecc7`). **Validat per l'usuari el 19/12/2026**: totes les proves de la taula de modes (bucle, pausa i represa, stop i tornada des del principi, un cop i última imatge, d'un cop acabat a bucle, de stop a pausa negre, visual nou en pausa, foto en stop i en bucle) han anat bé.

- Especificació actualitzada per l'usuari el 19/12 (commit `4384141`): nou ordre dels modes de Base+1 i Base+6, **0–63 bucle · 64–127 un cop · 128–191 pausa · 192–255 stop**, perquè amb el mode a 0 el vídeo es vegi. Respostes de l'usuari als tres dubtes:
  - De stop a pausa: continua negre. En passar a un cop o bucle, comença des del principi.
  - D'un cop a bucle: si el vídeo encara es reprodueix, continua sense tall i en acabar torna a començar; si ja havia acabat (aturat a l'última imatge), torna a començar des del principi en bucle.
  - Visual nou: sempre des del principi, amb el mode del moment. En stop, negre. En pausa, es queda aturat a la primera imatge.
- `canals.py`: `mode_reproduccio` amb l'ordre nou.
- `imatge.py` (nou): `CapaImatge`, màquina d'estats amb les regles de l'especificació. No parla amb l'mpv directament, i per això es prova al PC amb una pantalla simulada (`tests/test_imatge.py`, 26 proves).
  - Si el mode encara no és estable, es tracta com a bucle (el valor per defecte).
  - Si una ordre a l'mpv falla, l'estat no canvia i es reintenta a la volta següent.
  - En tornar el DMX després de la carta, el visual comença des del principi amb el mode del moment (com un visual nou).
- `reproductor.py`: `--keep-open=yes` (un cop es queda a l'última imatge); mètodes `carregar(ruta, bucle, pausa)`, `posar_bucle`, `posar_pausa`, `ha_acabat` (propietat `eof-reached`), `reiniciar_en_bucle` i `consulta` (llegeix una propietat de l'mpv amb `request_id`).
- `main.py`: fa servir `CapaImatge`; la línia d'estat i el monitor mostren la pantalla amb el mode, per exemple `01_movie.mp4 (pausa)`.
- Comprovat a la Pi directament per l'IPC (19/12), amb `02_video_20220718_sense_so.mp4` (66,8 s):
  - carregat en pausa: aturat a la primera imatge (`time-pos` 0);
  - un cop: en acabar, l'mpv es posa en pausa a l'última imatge (`eof-reached` = true); despausar-lo no el mou;
  - `reiniciar_en_bucle` el torna a començar i en arribar al final continua en bucle;
  - `loop-file` es pot canviar en calent.
- Proves locals: 77, totes correctes.

Comprovació (usuari): canviar el visual i el mode des de l'app ARDMX i veure que fa el que diu la taula; el monitor mostra el mode aplicat.

## Pas 3: 12 canals, filtre i monitor (19/12/2026)

Desplegat a la Pi (commits `c58d9c2` i `677be25`). **Validat per l'usuari el 19/12/2026**: amb valors diferents als 12 canals, el monitor mostrava els valors rebuts i els aplicats correctes (modes, fosos en segons), 39,5 trames/s sense errors, i pantalla negra amb un visual sense fitxer (185).

- `canals.py`: `EstatCanals` descodifica els 12 canals de la secció 5 de l'especificació.
  - Passen pel filtre de 3 trames: visual, àudio, efecte i els tres modes. Els modes es filtren ja descodificats (stop / un cop / bucle / pausa; efecte: un cop / bucle), perquè moure un fader dins del mateix tram no és un canvi.
  - S'apliquen de seguida: brillantor, fosos (0–255 → 0–10 s) i volums.
  - Abans del primer valor estable, els filtrats valen «-».
- `main.py`: la capa d'imatge continua igual que al pas 2 (només fa servir el visual). La línia d'estat cada 10 s inclou ara visual, àudio, efecte, modes, brillantor i volums. Els canvis de canal només en DEBUG.
- `dmx.py`: comptadors totals que no es posen a zero (`LectorDMX.totals()`), per al monitor.
- Monitor: `ardmx-media-monitor` (a `/usr/local/bin`, sense sudo).
  - No llegeix la UART: el servei publica l'estat cada 0,25 s a `/run/ardmx-media-estat/estat.json` (memòria, mai a la SD; escriptura atòmica). Per això no cal aturar el servei.
  - Mostra l'adreça, si arriba DMX, trames/s i BREAK/s (finestra d'1 s), errors, descartades, start code, la pantalla actual i, per a cada canal, el valor rebut i el valor aplicat.
  - `ardmx-media-monitor --un-cop` fa una sola lectura (útil per SSH).
- Unitat: `RuntimeDirectory=ardmx-media-estat` (0755). `install.sh` instal·la el monitor.
- `.gitattributes`: `tools/*` amb LF. Amb `core.autocrlf=true`, `git archive` hi posava CRLF i el monitor no s'executava a la Pi.
- `Estrella Reis.jpg` era al repositori des del commit `8f12988` (abans del `.gitignore`): tret del seguiment amb `git rm --cached`. El fitxer continua a la carpeta del PC i a l'historial de git.
- Proves locals: 51, totes correctes (inclosa una trama amb tots els canals a 0).
- Nota: les seccions 7 i 10 de l'especificació diuen «6 canals» (monitor i `canals.py`), però la taula i el pas 3 en diuen 12: s'han implementat els 12.

Comprovació (usuari): `ssh -t xavier@192.168.1.105 ardmx-media-monitor` i moure els canals 1–12 des de l'app ARDMX.

## Diagnòstic de trames/s (19/12/2026)

Motiu: al subpas 2c (targeta vella) el registre del servei donava 9–18 trames/s i 1700–2150 bytes/s, quan l'ARDMX n'envia ~40/s. Mesura sense canviar el codi.

Eina: `comptar_breaks.py` (fora del repositori, a `/tmp` de la Pi). Obre la UART com el servei (250000 baud, 8N2, PARMRK) i només compta BREAK (`FF 00 00`), errors de trama, bytes i longitud de trama, i els comptadors del kernel (`/proc/tty/driver/ttyAMA`: rx, fe, brk, oe). Amb el servei en marxa no es pot fer servir (dos lectors es repartirien les dades): es fa servir la línia `estat` del registre del servei (cada 10 s) i els comptadors del kernel.

| Cas | Servei | BREAK/s | Trames/s (servei) | Longitud trama | Errors de trama | `oe` kernel |
|---|---|---|---|---|---|---|
| Tots a 0 | aturat | 40,0 | — | 103 | 0 | 0 |
| Canals 1–12 a 255 | aturat | 40,0 | — | 103 | 12 (kernel `fe` 4) | 0 |
| Valors barrejats | aturat | 40,0 | — | 103 | 0 | 0 |
| Barrejats, canal 1 a 0 (negre) | en marxa | 40,0 | 39,9–40,1 | — | 0 | 0 |
| Vídeo 1080p, resta barrejats | en marxa | 39,8 | 39,7–39,8 | — | 0 | 0 |
| Vídeo 1080p, resta a 0 | en marxa | 40,2 (kernel) | 39,7–39,9 | — | 0 | 0 |
| Vídeo 1080p, resta a 255 | en marxa | 40,2 (kernel) | 39,7–39,8 | — | 0 | 0 |

- 30 s per cas. Trama de 103 bytes: start code + 102 canals. BREAK per segon entre 38 i 41.
- Amb 255 hi ha més bytes llegits perquè el kernel marca cada `0xFF` com a `FF FF` (PARMRK); quadra amb 12 canals per trama.
- Durant el vídeo: `mpv` ~185 % CPU, `python3` ~8 %, càrrega 1,6–2,6, swap 32 MB sense activitat (`vmstat` si/so ≈ 0). `kswapd0` fa un pic en carregar el vídeo.
- Comptador acumulat del kernel des de l'arrencada (7 h 40 min, ~1,1 milions de BREAK): `oe` 1, `fe` 36.

Hipòtesi:

- **La Pi rep i compta bé les ~40 trames/s, fins i tot amb el vídeo 1080p.** Ni la càrrega de l'`mpv` ni el bucle del servei fan perdre trames ni BREAK, i la FIFO de la UART no es desborda (`oe` 0).
- **La baixada del 2c venia de la font, no de la Pi.** En aquella mesura també baixaven els bytes/s (1700–2150, ara 4240) i les trames eren d'uns 150 bytes (ara 103). La Pi no pot rebre menys bytes dels que hi ha a la línia sense desbordament (`oe`), i el desbordament era pràcticament 0. Encaixa amb el que va dir l'usuari aquell dia («era problema meu»): l'ARDMX estava configurat d'una altra manera.
- Els pocs errors de trama amb 255 (12 en 30 s, 0 amb altres valors) són marginals: no fan perdre trames. Si al pas 3 hi ha valors erronis amb canals alts, és el primer que s'ha de mirar.
- No cal canviar el codi abans del pas 3. L'eina `ardmx-media-monitor` del pas 3 permetrà veure aquests números en directe sense aturar el servei.

## Estat de la Pi (20/12/2026)

- Targeta SD nova: Raspberry Pi OS Lite 64 bits (Debian 13 trixie, imatge del 18/12/2026), kernel 6.18. Adreça 192.168.1.105 (si `ardmxvideo.local` no es resol, fer servir l'adreça).
- `ardmx-media` actiu i habilitat. `getty@tty1`, `serial-getty@ttyAMA0` i `serial-getty@ttyS0` emmascarats. A la targeta nova no hi ha `ardmx-weston` ni `ardmx-video`.
- UART del DMX: `/dev/serial0` → `/dev/ttyAMA0` (`enable_uart=1`, `dtoverlay=miniuart-bt`).
- DAC: `dtoverlay=hifiberry-dac`; `/etc/alsa/conf.d/60-ardmx-media.conf`; `config.ini` amb `sortida = i2s`. Alimentació: convertidor de 12 V a 5 V pels pins 2 i 6 (per a proves al banc, font de paret de 2,5 A o més pel `PWR`).
- Continguts de prova: `audio/01_to_baix.mp3`, `audio/02_to_alt.mp3`, `efectes/01_bip.wav`, `efectes/02_doble_bip.mp3`, `efectes/03_llamp.mp4`.
- `cmdline.txt`: consola a tty3, HDMI forçat a 1920×1080 amb blanking reduït (`video=HDMI-A-1:1920x1080MR@60D`, funciona sense EDID), `quiet`, sense consola sèrie. Còpia de l'anterior: `cmdline.txt.ardmx-backup-before-rb`.
- Visuals: `01_movie.mp4`, `02_video_20220718_sense_so.mp4`, `03_estrella_reis.jpg`.
- Còpies sense secrets a `pi-config/` (targeta nova) i `pi-config/antiga/` (targeta vella).

## Codi

- `src/ardmx_media/main.py`: bucle principal; decideix carta / negre / fitxer segons el DMX i coordina les tres capes.
- `src/ardmx_media/dmx.py`: `LectorDMX` (250000 baud, 8N2).
- `src/ardmx_media/canals.py`: descodificació dels 12 canals i filtre de 3 trames.
- `tools/ardmx-media-monitor`: monitor en directe (llegeix `/run/ardmx-media-estat/estat.json`).
- `src/ardmx_media/continguts.py`: llistes numerades de `visual/`, `audio/` i `efectes/`.
- `src/ardmx_media/so.py`: capa de so amb fos encadenat (dos `mpv`).
- `src/ardmx_media/efectes.py`: capa d'efectes (un `mpv`).
- `src/ardmx_media/imatge.py`: capa d'imatge (visual i els 4 modes) i fos d'imatge (`FosImatge`).
- `src/ardmx_media/reproductor.py`: `mpv` de la pantalla (sortida forçada a 1920×1080, brillantor amb `contrast`, volum, fotos reduïdes a 1920×1080, imatge dels efectes) i `mpv` només d'àudio, tots amb IPC.
- `src/ardmx_media/config.py`: `/etc/ardmx-media/config.ini`.
- `src/ardmx_media/ordres.py`: capa d'ordres única i servidor del sòcol d'ordres.
- `tools/ardmx-media-ctl`: ordres per línia d'ordres (fa servir la capa d'ordres).
- `carta.png` (1920×1080) es genera amb `generar_carta.py`.
- Proves locals: `.venv/Scripts/python.exe -m unittest discover -s tests`: 184, totes correctes (4 només s'executen a la Pi).

## Què falta (v1)

- Pas 3: validat.
- Pas 4: validat. Pas 5: validat. Pas 6: validat. Pas 7: validat. Pas 8: validat.
- Pas 9a (partició de dades a `/data`): validat el 21/12/2026. Falten la protecció de només lectura (al final del projecte) i la prova de 20 talls de corrent.

## GitHub

- `proves`: branca de treball, amb els passos 1 a 8, 9a i 9b validats.
- `main`: passos 1 a 8, 9a i 9b, i els arranjaments de l'arrencada i dels reinicis (portada des de `proves` el 22/12/2026).
- Etiquetes dels estats validats: `pas2-validat` a `pas8-validat`, `pas9a-validat` i `pas9b-validat`.
- Els vídeos i les fotos de l'espectacle no van al repositori (`.gitignore`); els originals són a la carpeta del projecte del PC.

## Següent acció

1. Fet (21/12): convertidor de 12 V a 5 V, sense caigudes de voltatge ni soroll.
2. Fet: imatge de la targeta, verificada amb un segon lector. Fet: el llapis USB per OTG es detecta sense caigudes de tensió.
3. Fet: pas 9a, partició de dades a `/data`, validat. La protecció de només lectura, al final del projecte.
4. Fet: pas 9b, llapis USB dins `ardmx-media/` (càrrega i còpia de seguretat), validat el 22/12.
5. Provar el projector de l'espectacle amb el mode `1920x1080MR`.
6. Fet (22/12): el primer `mpv` ja no falla en reiniciar el servei (vegeu «Reinicis del servei»), pendent de validar.
7. Fet (22/12): arrencada negre fins al DMX i carta als 5 s sense DMX, comprovada amb DMX i sense (vegeu «Arrencada: negre fins al DMX»).

## Rollback

- Codi: `git checkout pas8-validat` (o l'etiqueta del pas que es vulgui), desplegar a `~/ardmx-media` i `sudo ./install.sh`.
- Arrencada: `sudo cp -a /boot/firmware/cmdline.txt.ardmx-backup-original /boot/firmware/cmdline.txt` (i el mateix amb `config.txt`), i `sudo reboot`. Sense SSH: des del PC, a la partició `bootfs`.
- Detalls a `pi-config/README.md`. No es canvien Wi-Fi ni SSH.
