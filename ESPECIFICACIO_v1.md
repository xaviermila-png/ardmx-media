# ARDMX Media — Especificació de la versió 1

Aquest document descriu què ha de fer la primera versió del programari de l'ARDMX Media. És la referència per desenvolupar-la. Si alguna cosa no queda clara o hi ha una decisió que no està aquí, **pregunta abans d'implementar-la**.

**Canvis del 18/12/2026:** bloc reservat 451–510 per a cinc mòduls; Base+11 passa a ser el mode de l'efecte; efectes `.mp4` (la imatge només si el Visual és 0); el mode "un cop" es queda a l'última imatge; reducció automàtica de fotos grans. **Canvi del 19/12:** nou ordre dels modes (0–63 bucle · 64–127 un cop · 128–191 pausa · 192–255 stop), perquè amb el mode a 0 el vídeo es vegi; regles de canvi entre modes. **Canvis del 21/12:** el mode de l'efecte (Base+11) va en dues meitats (0–127 un cop · 128–255 bucle), perquè pujar el control al màxim faci bucle; còpia de continguts des d'un llapis USB i còpia de seguretat al llapis, en mirall per carpeta, dins `ardmx-media/` i en dos passos (vegeu «Còpia des d'un llapis USB»).

## 1. Context

L'ARDMX Media és un mòdul per a pessebres que reprodueix vídeo i so en un projector, governat per DMX512 des d'un controlador ARDMX (o qualsevol controlador DMX). Fins ara se l'anomenava "ARDMX Video".

Ja hi ha un prototip que funciona en aquesta mateixa Pi: llegeix el DMX i, segons el valor del canal 1, reprodueix vídeos amb so per HDMI. **Parteix d'aquest codi** (revisa'l abans de començar). En concret, la classe `LectorDMX` de `dmx_rx.py` ja descodifica bé les trames: reaprofita-la.

### Maquinari (ja muntat)

| Element | Detall |
|---|---|
| Ordinador | Raspberry Pi Zero 2W, Raspberry Pi OS Lite 64 bits, accés SSH `xavier@ardmxvideo.local` |
| Entrada DMX | Mòdul MAX3485 d'autodirecció. El seu pin **TXD** (que és la sortida cap a la Pi) va al **GPIO15 / pin 10**. El RXD del mòdul queda sense connectar |
| UART | PL011 a `/dev/serial0` → `ttyAMA0`, amb `dtoverlay=miniuart-bt` (el Bluetooth queda a la mini UART per a ús futur). Consola sèrie desactivada |
| Vídeo | HDMI cap al projector |
| So | DAC I²S **PCM5102A** (en proves): BCK → GPIO18 (pin 12), LCK → GPIO19 (pin 35), DIN → GPIO21 (pin 40), SCK → GND, VIN → 5 V. Ara mateix el so surt per HDMI |

## 2. Abast de la v1

**Inclou:** mode DMX amb tres capes (imatge: vídeos i fotos; so de fons; efectes), brillantor, fosos i volum, sortida de so configurable, arrencada automàtica, resistència als talls de corrent, i còpia de continguts des d'un llapis USB i de seguretat al llapis, amb una ordre.

**No inclou** (versions posteriors, no ho implementis): el servidor Bluetooth i la connexió amb l'app, mode autònom, presentacions de fotos, càrrega per Wi-Fi.

**Però la v1 s'ha de dissenyar pensant que l'ARDMX Media es configurarà des de l'app ARDMX per Bluetooth (BLE).** La secció 8 diu què implica. L'objectiu és que afegir el Bluetooth a la v2 sigui afegir una peça nova, sense reescriure el que fa la v1.

## 3. Continguts

L'ARDMX Media treballa amb **tres capes independents**, que poden funcionar alhora:

| Capa | Què és | Surt per |
|---|---|---|
| **Imatge** | Vídeos (amb so o sense) i fotos | Imatge per HDMI al projector; el so dels vídeos, pel DAC |
| **So** | Música o so de fons: llarg, continu, pot anar en bucle | DAC |
| **Efectes** | Sons curts i puntuals, que es disparen un cop | DAC |

Exemple: una foto del cel estrellat (imatge), amb una música de fons en bucle (so) i, en un moment del cicle, unes campanes (efecte) que sonen per sobre de la música sense aturar-la.

### Tipus de fitxer

| Carpeta | Fitxers | Notes |
|---|---|---|
| `visual/` | `.mp4`, `.jpg`, `.png` | Un mp4 sense pista d'àudio és un vídeo sense so. Vídeos de 1080p com a màxim, millor a 30 imatges/s. Les fotos de més de 1920×1080 es redueixen automàticament (vegeu més avall) |
| `audio/` | `.mp3`, `.wav` | Música i sons de fons |
| `efectes/` | `.mp3`, `.wav`, `.mp4` | Sons curts, o vídeos curts amb so (per exemple, un llamp amb el tro) |

```
/srv/ardmx-media/
├── visual/
├── audio/
└── efectes/
```

### Numeració

A cada carpeta, el número d'un fitxer és el **número del principi del nom**: `03_estrella.jpg` és el visual 3, `02_pastors.mp3` (a `audio/`) és l'àudio 2, `5-campanes.mp3` (a `efectes/`) és l'efecte 5. Cada carpeta té la seva numeració, i es permeten forats.

- Un fitxer sense número al principi s'ignora i s'anota al registre.
- Si dos fitxers d'una carpeta tenen el mateix número, es fa servir el primer per ordre alfabètic i s'anota un avís.
- Les llistes es llegeixen a l'arrencada i després d'una còpia des del llapis USB. No cal detectar altres canvis en calent.

### Fotos grans

La GPU de la Zero 2W no pot carregar imatges de més de 2048 píxels d'amplada: una foto de 2688×1512 es veu amb colors erronis i blocs. En llegir els continguts, les fotos de més de 1920×1080 es redueixen amb Pillow, mantenint la proporció. La còpia reduïda es desa en una memòria cau a `/var/lib/ardmx-media/cache/` (o a la zona d'escriptura, quan el sistema sigui de només lectura), i es refà si l'original canvia (per data o mida). L'original no es toca mai.

### Còpia des d'un llapis USB

El llapis es connecta al port de dades de la Pi amb un cable OTG. Tot es fa **només amb una ordre** (ara `ardmx-media-ctl`, a la v2 des de l'app): endollar el llapis no fa res sol. Sistemes de fitxers: FAT32, exFAT, NTFS o ext4.

**Al llapis, tot va dins la carpeta `ardmx-media/`** de l'arrel, amb `visual/`, `audio/` i `efectes/` a dins i els fitxers numerats com a la Pi. La resta del llapis, inclòs `ardmx-media/LLEGEIX-ARDMX.txt`, no es toca mai.

```
LLAPIS/
└── ardmx-media/
    ├── LLEGEIX-ARDMX.txt   (no es toca)
    ├── visual/
    ├── audio/
    └── efectes/
```

#### Càrrega: del llapis a la Pi

- `ardmx-media-ctl usb` mostra què es farà, fitxer per fitxer (nou, substitueix, idèntic, esborra, ignorat), sense tocar res. `ardmx-media-ctl usb copia` ho executa. El llapis es munta només de lectura.
- Si no hi ha `ardmx-media/`, no es fa res i es diu. Si les carpetes són a l'arrel i no dins `ardmx-media/`, el pla ho avisa («les carpetes són a l'arrel: mou-les dins ardmx-media/») i no es copia.
- **Mirall per carpeta:** cada carpeta que és a `ardmx-media/` queda a la Pi **exactament igual**; els fitxers de la Pi que no hi són s'esborren. Una carpeta que no és al llapis, a la Pi no es toca.
- **Comparació** de cada fitxer del llapis amb la Pi:
  - no hi ha cap fitxer amb aquest número → **nou**;
  - mateix número i nom diferent → **substitueix** (el vell s'esborra);
  - mateix nom i mida diferent → **substitueix**;
  - mateix nom i mateixa mida → es compara el contingut (byte a byte): si és diferent, **substitueix**; si és igual, **idèntic** (no es copia).
- **En acabar**, el servei torna a llegir les llistes sense reiniciar-se. Si s'ha esborrat el fitxer que es veu o sona en aquell moment, es comporta com si el número ja no existís (negre o silenci), i s'anota al registre.

#### Còpia de seguretat: de la Pi al llapis

- `ardmx-media-ctl usb desa` mostra el pla; `ardmx-media-ctl usb desa copia` l'executa.
- És el mirall a la inversa de les tres carpetes dins `ardmx-media/`, que es creen si no hi són: al llapis hi queda **exactament el que té la Pi**, i s'esborra el que sobra dins d'aquestes tres carpetes. La resta del llapis no es toca.
- Sense carpetes amb data i sense la configuració: només els continguts.
- El llapis es munta amb escriptura **només durant la còpia** (el pla el munta només de lectura).
- Abans de copiar es comprova que hi hagi prou espai al llapis. En un llapis **FAT32**, un fitxer de més de 4 GB no s'hi pot desar: el pla ho avisa i no es copia res (cal un llapis exFAT).
- FAT32, exFAT i NTFS no distingeixen majúscules: un fitxer que només canvia de majúscules es substitueix pel nom de la Pi.

#### En totes dues direccions

- **Ordre:** primer es copia tot el que és nou o ha canviat. Només si totes les còpies han anat bé (i el llapis encara respon) s'esborren els fitxers sobrants. Si es treu el llapis, hi ha un error o no hi ha espai, no s'esborra res.
- Cada fitxer s'escriu amb un nom temporal i es canvia pel definitiu quan és sencer i desat: un tall de corrent a mitja còpia deixa el fitxer vell o el nou, mai un de mig copiat.
- A la v2, l'app farà servir els dos passos (pla i execució) com a pantalla de confirmació.

## 4. Configuració

Un fitxer de text `/etc/ardmx-media/config.ini`, amb valors per defecte si falta:

```ini
[dmx]
adreca = 1            ; adreça base, 1..501

[so]
sortida = i2s         ; i2s (DAC PCM5102A, per defecte) o hdmi (proves)

[general]
carpeta = /srv/ardmx-media

[pantalla]
carta_sense_dmx = 5   ; segons sense DMX abans de mostrar la carta d'ajust (0 = mai)
```

Si el fitxer té un error, el programa ha d'arrencar igualment amb els valors per defecte i anotar-ho al registre. No ha de quedar mai la pantalla sense control.

A la v1 el fitxer s'edita per SSH. A la v2 l'escriurà el programa mateix, quan l'app canviï un valor per Bluetooth. Per això:
- Ha de viure en una zona on es pugui escriure encara que el sistema sigui de només lectura (vegeu la secció 9). Si cal, mou-lo d'`/etc` i digues-me on queda.
- El programa l'ha de poder **desar ell mateix de manera atòmica** (fitxer temporal i `rename`), perquè un tall de corrent mentre s'escriu no el deixi malmès.
- Un canvi de configuració s'ha de poder **aplicar en calent**, sense reiniciar el servei. Per exemple, canviar l'adreça DMX ha de tenir efecte a la trama següent.

## 5. Control per DMX

El mòdul ocupa **12 canals** a partir de l'adreça base. És un múltiple de 3, com els grups de canals de l'app ARDMX.

| Canal | Capa | Funció | Valors |
|---|---|---|---|
| Base+0 | Imatge | **Visual** | 0 = cap (negre) · 1–255 = vídeo o foto amb aquest número |
| Base+1 | Imatge | Mode | 0–63 bucle · 64–127 reprodueix un cop · 128–191 pausa · 192–255 stop |
| Base+2 | Imatge | Brillantor | 0 = negre · 255 = imatge original |
| Base+3 | Imatge | Durada del fos | 0 = canvi directe · 255 = 10 s (lineal) |
| Base+4 | Imatge | Volum del so del vídeo | 0 = silenci · 255 = màxim |
| Base+5 | So | **Àudio** | 0 = cap · 1–255 = àudio amb aquest número |
| Base+6 | So | Mode | igual que Base+1 |
| Base+7 | So | Volum | 0 = silenci · 255 = màxim |
| Base+8 | So | Durada del fos d'àudio | 0 = canvi directe · 255 = 10 s (lineal) |
| Base+9 | Efectes | **Efecte** | 0 = res · 1–255 = reprodueix l'efecte amb aquest número |
| Base+10 | Efectes | Volum dels efectes | 0 = silenci · 255 = màxim |
| Base+11 | Efectes | Mode de l'efecte | 0–127 un cop · 128–255 bucle mentre l'Efecte no sigui 0 |

Amb 12 canals, l'adreça base màxima és la 501. Per a pessebres amb diversos mòduls, els canals **451–510** es reserven per a fins a **cinc** ARDMX Media (adreces 451, 463, 475, 487 i 499), i deixen els canals 1–450 (150 grups de 3) per als llums. L'adreça per defecte de fàbrica continua sent configurable; per a un sol mòdul es recomana la 451.

### Comportament de la capa d'imatge

- **Filtre de canvis:** el visual, l'àudio, els dos modes i l'efecte només canvien quan el valor nou s'ha repetit en **3 trames seguides**. Així una trama errònia no canvia res. Brillantor i volums s'apliquen de seguida.
- **Visual inexistent:** si el número no correspon a cap fitxer, es comporta com el 0 (negre) i s'anota al registre.
- **Vídeos:**
  - **Per defecte (mode a 0) el vídeo va en bucle**, perquè els canals de l'ARDMX valen 0 si no es programen: posant només el Visual, ja es veu.
  - **Bucle:** es repeteix sense parar.
  - **Stop:** pantalla negra i el so del vídeo en silenci, però el visual queda seleccionat. En passar a un cop o bucle, comença des del principi. De stop a pausa: continua negre.
  - **Reprodueix un cop:** en acabar, **es queda a l'última imatge** (per exemple, l'estel aturat sobre la cova) fins que canviï el visual o el mode. El so del vídeo s'acaba. Amb mpv, `keep-open`.
  - **Pausa:** congela la imatge i atura el so del vídeo. En tornar a un cop o bucle, continua des d'on era.
  - **D'un cop a bucle:** si el vídeo encara es reprodueix, continua sense tall i en acabar torna a començar; si ja havia acabat (aturat a l'última imatge), torna a començar des del principi en bucle.
  - **Visual nou:** el fitxer nou sempre comença des del principi, amb el mode del moment. En stop, negre. En pausa, es carrega i es queda aturat a la primera imatge.
- **Fotos:** la foto es queda a la pantalla mentre el canal la seleccioni, en qualsevol mode excepte stop (negre).
- **Canvi de visual amb fos:** amb el canal de fos > 0, fa un fos a negre del visual actual (imatge i so del vídeo) i un fos d'entrada del nou, cadascun amb la meitat de la durada. No cal fos encadenat entre dos vídeos: la Zero 2W no en té prou potència.
- **Brillantor:** 0 ha de ser **negre pur** i 255 la imatge sense tocar. Ha de ser fluid, sense batzegades i sense carregar massa la CPU. Tria tu el mètode (propietats de l'mpv, filtre, capa superposada...) i explica'm per què l'has triat.

### Comportament de la capa de so

- Funciona igual que la capa d'imatge, però només amb so: l'àudio seleccionat sona mentre el canal té el valor, amb els mateixos quatre modes.
- És **independent** de la capa d'imatge: canviar de visual no atura la música, i canviar d'àudio no toca la imatge.
- **Canvi d'àudio amb fos:** el fos d'àudio fa baixar el volum de l'actual i pujar el del nou, amb la durada de Base+8.
- **Àudio inexistent:** silenci i s'anota al registre.

### Comportament dels efectes

- Sonen **per sobre** del so del vídeo i de la música, sense aturar-los.
- **Tipus de fitxer:** un `.mp3` o `.wav` és només so. Un `.mp4` és imatge i so, però **la imatge només es projecta si el canal Visual és 0** (pantalla negra). Si hi ha qualsevol visual en pantalla (vídeo o foto), de l'efecte només en sona el so: **la capa d'imatge no s'interromp mai per un efecte.** Per superposar un llamp a un cel, es fa servir un segon ARDMX Media amb el seu projector.
- **Mode de l'efecte (Base+11):** 0–127 **un cop**, 128–255 **bucle** (pujar el control al màxim fa bucle). En mode **un cop**, sona una vegada. En mode **bucle**, es repeteix mentre el canal Efecte mantingui el valor, i s'atura quan passa a 0 (o canvia a un altre efecte).
- Un efecte es dispara quan el canal passa a un valor diferent de 0, o canvia a un altre valor diferent de 0. Si el canal es queda amb el mateix valor, no es repeteix: per tornar-lo a disparar, el canal ha de passar abans per 0. Normalment els dispara un event de l'ARDMX.
- Si arriba un efecte nou mentre en sona un altre, el nou substitueix l'anterior.

### Sense DMX i arrencada

- **Sense DMX:** si deixen d'arribar trames, es manté l'últim estat de les tres capes durant els segons de `carta_sense_dmx` (5 per defecte). Si passat aquest temps encara no arriba DMX, es mostra la **carta d'ajust** i tot el so s'atura. Quan el DMX torna, s'obeeix de nou immediatament. Amb `carta_sense_dmx = 0` no es mostra mai la carta i es manté l'últim estat indefinidament.
- **A l'arrencada**, fins que arriba la primera trama DMX: **carta d'ajust** i silenci.

## 6. Pantalla i so

### Pantalla negra

El prototip mostra una pantalla blava quan el canal 1 és 0. Ara es distingeix entre dos estats:

- **Negre pur** quan arriba DMX i no s'ha de veure res: visual 0, stop i entre visuals (un vídeo en mode "un cop" no acaba en negre: es queda a l'última imatge). Durant l'espectacle, qualsevol altra cosa es veuria al fons del pessebre.
- **Carta d'ajust** (imatge fixa amb el logo) quan no hi ha DMX: a l'arrencada fins a la primera trama, després de `carta_sense_dmx` segons sense senyal, i amb l'ordre "identifica't" (secció 8).

En cap cas s'ha de veure:
- text de la consola, ni el cursor;
- el logo o els missatges de l'mpv;
- l'escriptori o la pantalla d'arrencada de la Raspberry.

### Carta d'ajust

Serveix per saber, en muntar el pessebre, que el mòdul està en marxa. **A la v1 és una imatge fixa**: un fitxer `carta.png` (1920 × 1080) amb el logo i el nom "ARDMX Media", sense dades variables. Les dades en directe (adreça, estat del DMX, IP...) es veuran a l'app a la v2. Si més endavant es vol una carta amb dades, es farà generant de nou aquest PNG, sense canviar la manera de mostrar-lo.

La carta es mostra com qualsevol altre contingut: l'mpv carrega la imatge i la deixa a la pantalla. No fa so.

### Pantalla: mpv directe, sense Weston

Weston ha donat problemes (desconnecta la sortida HDMI i entra en cicles de reinici). A la v1 **no es fa servir cap compositor**:

- Un **sol procés mpv permanent**, que dibuixa directament a la pantalla per DRM/KMS (`--vo=gpu --gpu-context=drm` o `--vo=drm`, el que funcioni millor a la Zero 2W), en pantalla completa, i que es controla per IPC (sòcol).
- El negre és el fons de l'mpv quan no reprodueix res (o una imatge negra), i la carta d'ajust és `carta.png`. Els vídeos i les fotos es carreguen al mateix procés; la música i els efectes poden anar en processos d'àudio a part.
- **La sortida HDMI s'ha de forçar com a connectada** a `cmdline.txt` (per exemple `video=HDMI-A-1:1920x1080@60D`, la `D` força la connexió), perquè apagar, encendre o desconnectar el projector no faci desaparèixer la pantalla.
- La consola no s'ha de veure: sense logo d'arrencada, sense cursor i sense text (`quiet`, `logo.nologo`, `vt.global_cursor_default=0`, consola a un altre terminal).
- **El prototip antic s'ha de poder recuperar** en qualsevol moment: no l'esborris i deixa escrit al `CLAUDE.md` com tornar-hi.

### Sortida de so

- **Tot el so surt pel DAC PCM5102A** (`sortida = i2s`, valor per defecte): el so dels vídeos, la música i els efectes. El so per HDMI queda desactivat.
- `sortida = hdmi` es manté només com a opció de proves.
- **Important:** fins a tres sons poden sonar alhora (el del vídeo, la música i un efecte). El controlador del DAC I²S només admet un flux d'àudio a la vegada, així que cal una mescla. A la Pi ja hi ha PipeWire, que ho pot fer; si no, ALSA `dmix`. Comprova que les tres fonts sonin juntes sense talls.

## 7. Funcionament com a servei

- Un servei `systemd` (`ardmx-media.service`) que s'engega sol en arrencar i es reinicia si falla (`Restart=always`). No ha d'esperar la xarxa per arrencar.
- **Només un programa pot llegir la UART.** Els serveis del prototip (`ardmx-video.service` i, si no es fa servir, `ardmx-weston.service`) s'han de desactivar a la Pi.
- Objectiu: imatge negra controlada tan aviat com sigui possible, i obeir el DMX en **menys de 30 segons** des que arriba el corrent.
- **Registre** al `journald`. Cada 10 segons, una línia d'estat: adreça, trames/s rebudes, errors de trama, visual, àudio i efecte actuals, modes, brillantor i volums. Els canvis de canal només en nivell DEBUG, perquè una transició de l'ARDMX en genera desenes per segon i s'escriurien a la SD.
- Un avís que es repeteix (per exemple, "falta el fitxer de configuració") s'anota una sola vegada, no a cada lectura.
- Una eina de diagnòstic, `ardmx-media-monitor`, que mostri en directe els 12 canals rebuts i les trames/s, sense haver d'aturar el servei.

## 8. Preparat per a la configuració des de l'app (Bluetooth)

A la v2, l'app ARDMX es connectarà a l'ARDMX Media per BLE, igual que ara es connecta a l'ARDMX One i a l'ARDMX EVO. La v1 no implementa el Bluetooth, però ha de deixar-ho tot a punt:

- **Una capa d'ordres única.** Tot el que es podrà fer des de l'app passa per un sol mòdul (`ordres.py`) amb funcions clares, que no depenen de qui les crida: llegir l'estat, canviar l'adreça, canviar la sortida de so, llistar els continguts de les tres carpetes, fer una prova d'un visual, d'un àudio o d'un efecte, **identificar el mòdul** (mostrar la carta d'ajust uns 10 segons, encara que hi hagi DMX, per saber quin projector és quin) llegir la versió, i copiar continguts des d'un llapis USB o desar-los al llapis, en dos passos (què es farà, i fer-ho). El servidor BLE de la v2 només haurà de traduir missatges a aquestes funcions.
- **Una eina local que ja faci servir aquesta capa.** `ardmx-media-ctl`, per línia d'ordres, per exemple `ardmx-media-ctl adreca 487` o `ardmx-media-ctl visuals`. Es comunica amb el servei en marxa (per exemple, per un sòcol Unix). Així podem provar ara, per SSH, tot el que després farà l'app.
- **Ordres de l'app i DMX conviuen.** Una prova llançada des de l'app passa per davant del DMX mentre dura, i després es torna a obeir el DMX. Proposa'm com ho resols.
- **El mateix protocol que la resta de la família.** L'app parla amb els ARDMX amb missatges de text `!Vxx=valor$` (escriure) i `!Vxx=?$` (llegir), i identifica l'aparell amb `V64`, que respon un JSON com `{"tipus":"ARDMX_ONE","firmware":"2.0.0",...}`. L'ARDMX Media respondrà `"tipus":"ARDMX_MEDIA"`. L'aparell mai envia dades sense que l'app les demani: l'app les consulta. Els números de variable concrets els definirem a la v2, però el disseny de la capa d'ordres ha d'encaixar amb aquest protocol.
- **El Bluetooth de la Pi ha de seguir funcionant** amb la configuració actual (`miniuart-bt`): no el desactivis.
- **La llista de continguts** (número, nom del fitxer, tipus, durada) s'ha de poder obtenir en un format compacte, perquè l'app la pugui llegir per BLE i mostrar els noms dels fitxers.

## 9. Robustesa als talls de corrent

El mòdul s'apaga tallant el corrent. Al final de la v1, quan tot funcioni:
- Configura el sistema perquè un tall de corrent no pugui corrompre la targeta (per exemple, l'overlay de només lectura de `raspi-config`).
- La carpeta de continguts i la configuració han de quedar en una zona on el **programa mateix** pugui escriure en qualsevol moment, sense reiniciar ni desactivar la protecció, perquè a la v2 l'app hi escriurà la configuració i hi copiarà continguts. La solució més probable és una partició de dades separada. Proposa-la.
- **Aquest pas, demana'm confirmació abans de fer-lo** i explica'm com desfer-lo.

## 10. Estructura del projecte

```
ardmx-media/
├── CLAUDE.md
├── ESPECIFICACIO_v1.md
├── src/ardmx_media/
│   ├── dmx.py          # lectura de la UART i LectorDMX
│   ├── canals.py       # descodificació dels 12 canals i filtre de 3 trames
│   ├── continguts.py   # llistes de visuals, àudios i efectes per número
│   ├── reproductor.py  # control de l'mpv: capes d'imatge, so i efectes
│   ├── config.py       # lectura, desament atòmic i aplicació en calent
│   ├── ordres.py       # capa d'ordres única (la farà servir el BLE a la v2)
│   └── main.py
├── tools/ardmx-media-monitor
├── tools/ardmx-media-ctl
├── systemd/ardmx-media.service
├── install.sh          # instal·la dependències, servei i configuració a la Pi
└── tests/              # proves sense maquinari
```

- Python 3 amb les llibreries de Debian sempre que es pugui (`python3-serial`, `mpv`...). Evita dependències difícils d'instal·lar.
- **Proves automàtiques** de la descodificació DMX (trames simulades, inclosa una trama amb tots els canals a 0), del filtre de 3 trames, de la numeració de fitxers i de la lògica de modes. Han de poder-se executar al PC, sense la Pi.
- Comentaris del codi i missatges del registre en **català**.

## 11. Ordre de treball

Fes-ho per passos. **Atura't després de cada pas**, explica'm què has fet i com ho puc comprovar, i espera que t'ho validi.

| Pas | Què | Com es comprova |
|---|---|---|
| 1 | Estructura del projecte, configuració i servei `systemd` que arrenca sol | Reinicio la Pi i el servei està en marxa |
| 2 | Pantalla: mpv directe sense Weston, negre pur i carta d'ajust fixa | Reinicio sense DMX i surt la carta; connecto l'ARDMX amb el canal de visual a 0 i queda negre; desconnecto el DMX i als 5 s torna la carta; apago i engego el projector i la imatge torna sola |
| 3 | Lectura DMX i descodificació dels 12 canals, amb el filtre i el monitor | El monitor mostra els valors que envio des de l'app ARDMX |
| 4 | Capa d'imatge: vídeos amb so i sense, fotos, i els 4 modes | Canvio el visual i el mode des de l'app i fa el que diu la taula |
| 5 | Brillantor, fos d'imatge i volum del vídeo | Faig una transició lineal de brillantor a l'ARDMX i es veu fluida |
| 6 | Tot el so pel DAC PCM5102A, amb la mescla | El so dels vídeos surt pel DAC; amb `hdmi` surt pel projector |
| 7 | Capa de so i efectes (so i vídeo, un cop i bucle) | Amb una foto a la pantalla sona una música en bucle; un event de l'ARDMX dispara un efecte i la música no s'atura; un efecte `.mp4` amb el Visual a 0 es veu i se sent, i amb una foto a la pantalla només se sent; un efecte en bucle s'atura en posar el canal a 0 |
| 8 | Capa d'ordres i `ardmx-media-ctl`: estat, adreça, sortida de so, llista de continguts, prova de visual, d'àudio i d'efecte, identifica't | Canvio l'adreça amb `ardmx-media-ctl` mentre el DMX funciona, i el mòdul passa a obeir els canals nous sense reiniciar |
| 9 | Robustesa: talls de corrent i partició de dades (amb confirmació prèvia) | 20 talls de corrent seguits, també mentre desa la configuració, i sempre arrenca bé |

## 12. Normes de treball

- El codi s'executa a la Pi `xavier@ardmxvideo.local`. Desplega amb `install.sh` i prova per SSH.
- Mantén el `CLAUDE.md` al dia amb la manera de treballar del projecte. `ESPECIFICACIO_v1.md` és l'única especificació vàlida: el `SPEC.md` del prototip és obsolet.
- **No toquis la configuració de Wi-Fi ni d'SSH**: si es perden, no puc accedir a la Pi sense pantalla i teclat.
- Abans de modificar `/boot/firmware/config.txt` o `cmdline.txt`, fes-ne una còpia de seguretat.
- **Un problema conegut i pendent:** en algunes proves, quan tots els canals de l'ARDMX són a 0, deixaven d'arribar trames completes. Encara l'estem investigant al maquinari. Si te'l trobes, no intentis amagar-lo al programari: registra-ho (trames/s, BREAK, errors) i avisa'm.
