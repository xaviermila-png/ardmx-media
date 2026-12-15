# ARDMX Media — Especificació de la versió 1

Aquest document descriu què ha de fer la primera versió del programari de l'ARDMX Media. És la referència per desenvolupar-la. Si alguna cosa no queda clara o hi ha una decisió que no està aquí, **pregunta abans d'implementar-la**.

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

**Inclou:** mode DMX, reproducció de vídeo (amb so o sense) i de so sol, efectes de so, brillantor, fosos i volum, sortida de so configurable, arrencada automàtica i resistència als talls de corrent.

**No inclou** (versions posteriors, no ho implementis): el servidor Bluetooth i la connexió amb l'app, mode autònom, presentacions de fotos, còpia de continguts des del USB, càrrega per Wi-Fi.

**Però la v1 s'ha de dissenyar pensant que l'ARDMX Media es configurarà des de l'app ARDMX per Bluetooth (BLE).** La secció 8 diu què implica. L'objectiu és que afegir el Bluetooth a la v2 sigui afegir una peça nova, sense reescriure el que fa la v1.

## 3. Continguts

### Tipus de fitxer

| Fitxer | Què fa |
|---|---|
| `.mp4` amb pista d'àudio | Vídeo amb so |
| `.mp4` sense pista d'àudio | Vídeo sense so |
| `.mp3` o `.wav` | Només so. La pantalla queda en **negre** |

### Carpetes

```
/srv/ardmx-media/
├── clips/      # vídeos i sons del canal de clip (mp4, mp3, wav barrejats)
└── efectes/    # sons curts del canal d'efectes (mp3, wav)
```

### Numeració

El número d'un clip o d'un efecte és el **número del principi del nom del fitxer**: `07_lluna.mp4` és el clip 7, `3-campanes.mp3` és l'efecte 3. Es permeten forats (pot haver-hi un clip 1 i un clip 5 sense els del mig).

- Un fitxer sense número al principi s'ignora i s'anota al registre.
- Si dos fitxers tenen el mateix número, es fa servir el primer per ordre alfabètic i s'anota un avís.
- La llista es llegeix a l'arrencada. No cal detectar canvis en calent.

## 4. Configuració

Un fitxer de text `/etc/ardmx-media/config.ini`, amb valors per defecte si falta:

```ini
[dmx]
adreca = 1            ; adreça base, 1..507

[so]
sortida = i2s         ; i2s (DAC PCM5102A) o hdmi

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

El mòdul ocupa **6 canals** a partir de l'adreça base:

| Canal | Funció | Valors |
|---|---|---|
| Base+0 | **Clip** | 0 = cap (pantalla negra i silenci) · 1–255 = clip amb aquest número |
| Base+1 | **Mode** | 0–63 stop · 64–127 reprodueix un cop · 128–191 bucle · 192–255 pausa |
| Base+2 | **Brillantor** | 0 = negre · 255 = imatge original |
| Base+3 | **Durada del fos** | 0 = canvi directe · 255 = 10 s (lineal) |
| Base+4 | **Volum** | 0 = silenci · 255 = màxim. S'aplica al clip i als efectes |
| Base+5 | **Efecte de so** | 0 = res · 1–255 = reprodueix l'efecte amb aquest número una vegada |

### Comportament detallat

- **Filtre de canvis:** el clip, el mode i l'efecte només canvien quan el valor nou s'ha repetit en **3 trames seguides**. Així una trama errònia no canvia res. La brillantor i el volum s'apliquen de seguida.
- **Clip inexistent:** si el número no correspon a cap fitxer, es comporta com el clip 0 (negre i silenci) i s'anota al registre.
- **Mode stop:** pantalla negra i silenci, però el clip queda seleccionat. En passar a play o bucle, comença des del principi.
- **Reprodueix un cop:** en acabar el clip, pantalla negra i silenci.
- **Pausa:** congela la imatge i atura el so. En tornar a play o bucle, continua des d'on era.
- **Canvi de clip amb fos:** amb el canal de fos > 0, fa un fos a negre (imatge i so) del clip actual i un fos d'entrada del nou, cadascun amb la meitat de la durada. No cal fos encadenat entre dos vídeos: la Zero 2W no en té prou potència.
- **Brillantor:** 0 ha de ser **negre pur** i 255 la imatge sense tocar. Ha de ser fluid, sense batzegades i sense carregar massa la CPU. Tria tu el mètode (propietats de l'mpv, filtre, capa superposada...) i explica'm per què l'has triat.
- **Efectes:** sonen **per sobre** del clip, sense aturar-lo. Un efecte es dispara quan el canal passa a un valor diferent de 0, o canvia a un altre valor diferent de 0. Si torna al mateix valor sense passar per 0, no es repeteix. Si arriba un efecte nou mentre en sona un altre, el nou substitueix l'anterior.
- **Sense DMX:** si deixen d'arribar trames, es manté l'últim estat (clip, mode, brillantor, volum) durant els segons de `carta_sense_dmx` (5 per defecte). Si passat aquest temps encara no arriba DMX, es mostra la **carta d'ajust** amb el missatge "sense senyal DMX" i silenci. Quan el DMX torna, s'obeeix de nou immediatament. Amb `carta_sense_dmx = 0` no es mostra mai la carta i es manté l'últim estat indefinidament.
- **A l'arrencada**, fins que arriba la primera trama DMX: **carta d'ajust** i silenci.

## 6. Pantalla i so

### Pantalla negra

El prototip mostra una pantalla blava quan el canal 1 és 0. Ara es distingeix entre dos estats:

- **Negre pur** quan arriba DMX i no s'ha de veure res: clip 0, stop, final d'un clip, fitxer d'àudio sol i entre clips. Durant l'espectacle, qualsevol altra cosa es veuria al fons del pessebre.
- **Carta d'ajust** quan no hi ha DMX: a l'arrencada fins a la primera trama, després de `carta_sense_dmx` segons sense senyal, i amb l'ordre "identifica't" (secció 8).

En cap cas s'ha de veure:
- text de la consola, ni el cursor;
- el logo o els missatges de l'mpv;
- l'escriptori o la pantalla d'arrencada de la Raspberry.

### Carta d'ajust

Serveix per saber, en muntar el pessebre, que el mòdul està en marxa i com està configurat. La genera el programa (no és una imatge fixa), de manera que les dades són sempre les actuals:

- nom i versió: "ARDMX Media 1.0.0";
- adreça DMX i canals que ocupa (per exemple "Adreça 487 · canals 487–492");
- estat del DMX: "Sense senyal DMX" o "Rebent DMX · 40 trames/s";
- adreça IP i nom de xarxa (per poder-hi entrar per SSH);
- nombre de clips i d'efectes trobats, i si n'hi ha amb errors de nom;
- sortida de so configurada (i2s o hdmi).

Ha de ser llegible a 2 metres en un projector petit: lletra gran i poca informació per línia. Pot portar un fons de color i un dibuix de carta d'ajust clàssica, però mai so.

### Pantalla: Weston o directe

El prototip fa servir Weston en mode kiosk, i el fons blau ve d'aquí. Abans d'implementar el pas 2, **proposa'm** si és millor mantenir Weston (amb fons negre) o prescindir-ne i que l'mpv dibuixi directament a la pantalla (DRM/KMS), tenint en compte el temps d'arrencada, la càrrega de la Zero 2W i com es dibuixarà la carta d'ajust.

### Sortida de so

- `sortida = i2s`: tot el so (clips i efectes) surt pel DAC PCM5102A (`dtoverlay=hifiberry-dac` o equivalent). El so per HDMI queda desactivat.
- `sortida = hdmi`: tot surt per HDMI.
- **Important:** el clip i l'efecte sonen alhora. El controlador del DAC I²S només admet un flux d'àudio a la vegada, així que cal una mescla (ALSA `dmix` o un altre mètode). Comprova que funcioni amb les dues sortides.

## 7. Funcionament com a servei

- Un servei `systemd` (`ardmx-media.service`) que s'engega sol en arrencar i es reinicia si falla (`Restart=always`). No ha d'esperar la xarxa per arrencar.
- **Només un programa pot llegir la UART.** Els serveis del prototip (`ardmx-video.service` i, si no es fa servir, `ardmx-weston.service`) s'han de desactivar a la Pi.
- Objectiu: imatge negra controlada tan aviat com sigui possible, i obeir el DMX en **menys de 30 segons** des que arriba el corrent.
- **Registre** al `journald`. Cada 10 segons, una línia d'estat: adreça, trames/s rebudes, errors de trama, clip actual, mode, brillantor i volum. Els canvis de canal només en nivell DEBUG, perquè una transició de l'ARDMX en genera desenes per segon i s'escriurien a la SD.
- Un avís que es repeteix (per exemple, "falta el fitxer de configuració") s'anota una sola vegada, no a cada lectura.
- Una eina de diagnòstic, `ardmx-media-monitor`, que mostri en directe els 6 canals rebuts i les trames/s, sense haver d'aturar el servei.

## 8. Preparat per a la configuració des de l'app (Bluetooth)

A la v2, l'app ARDMX es connectarà a l'ARDMX Media per BLE, igual que ara es connecta a l'ARDMX One i a l'ARDMX EVO. La v1 no implementa el Bluetooth, però ha de deixar-ho tot a punt:

- **Una capa d'ordres única.** Tot el que es podrà fer des de l'app passa per un sol mòdul (`ordres.py`) amb funcions clares, que no depenen de qui les crida: llegir l'estat, canviar l'adreça, canviar la sortida de so, llistar clips i efectes, fer una prova d'un clip o d'un efecte, **identificar el mòdul** (mostrar la carta d'ajust uns 10 segons, encara que hi hagi DMX, per saber quin projector és quin) i llegir la versió. El servidor BLE de la v2 només haurà de traduir missatges a aquestes funcions.
- **Una eina local que ja faci servir aquesta capa.** `ardmx-media-ctl`, per línia d'ordres, per exemple `ardmx-media-ctl adreca 487` o `ardmx-media-ctl clips`. Es comunica amb el servei en marxa (per exemple, per un sòcol Unix). Així podem provar ara, per SSH, tot el que després farà l'app.
- **Ordres de l'app i DMX conviuen.** Una prova de clip llançada des de l'app passa per davant del DMX mentre dura, i després es torna a obeir el DMX. Proposa'm com ho resols.
- **El mateix protocol que la resta de la família.** L'app parla amb els ARDMX amb missatges de text `!Vxx=valor$` (escriure) i `!Vxx=?$` (llegir), i identifica l'aparell amb `V64`, que respon un JSON com `{"tipus":"ARDMX_ONE","firmware":"2.0.0",...}`. L'ARDMX Media respondrà `"tipus":"ARDMX_MEDIA"`. L'aparell mai envia dades sense que l'app les demani: l'app les consulta. Els números de variable concrets els definirem a la v2, però el disseny de la capa d'ordres ha d'encaixar amb aquest protocol.
- **El Bluetooth de la Pi ha de seguir funcionant** amb la configuració actual (`miniuart-bt`): no el desactivis.
- **La llista de continguts** (número, nom del fitxer, tipus, durada) s'ha de poder obtenir en un format compacte, perquè l'app la pugui llegir per BLE i mostrar els noms dels clips.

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
│   ├── canals.py       # descodificació dels 6 canals i filtre de 3 trames
│   ├── continguts.py   # llista de clips i efectes per número
│   ├── reproductor.py  # control de l'mpv: clip, efectes, brillantor, fosos, volum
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
| 2 | Pantalla: negre pur i carta d'ajust (després de la proposta Weston o directe) | Reinicio sense DMX i surt la carta d'ajust amb l'adreça i "sense senyal"; connecto l'ARDMX amb el canal de clip a 0 i la pantalla queda negra; desconnecto el DMX i als 5 s torna la carta |
| 3 | Lectura DMX i descodificació dels 6 canals, amb el filtre i el monitor | El monitor mostra els valors que envio des de l'app ARDMX |
| 4 | Reproducció de clips: mp4 amb so, mp4 sense so, mp3 amb pantalla negra, i els 4 modes | Canvio el clip i el mode des de l'app i fa el que diu la taula |
| 5 | Brillantor, fosos i volum | Faig una transició lineal de brillantor a l'ARDMX i es veu fluida |
| 6 | Sortida de so I²S amb el PCM5102A, i opció HDMI | Sento el so pel DAC; canvio a `hdmi` i surt pel projector |
| 7 | Efectes de so per sobre del clip | Un event de l'ARDMX dispara un efecte i el clip no s'atura |
| 8 | Capa d'ordres i `ardmx-media-ctl`: estat, adreça, sortida de so, llista de continguts, prova de clip i d'efecte, identifica't | Canvio l'adreça amb `ardmx-media-ctl` mentre el DMX funciona, i el mòdul passa a obeir els canals nous sense reiniciar |
| 9 | Robustesa: talls de corrent i partició de dades (amb confirmació prèvia) | 20 talls de corrent seguits, també mentre desa la configuració, i sempre arrenca bé |

## 12. Normes de treball

- El codi s'executa a la Pi `xavier@ardmxvideo.local`. Desplega amb `install.sh` i prova per SSH.
- Mantén el `CLAUDE.md` al dia amb la manera de treballar del projecte. `ESPECIFICACIO_v1.md` és l'única especificació vàlida: el `SPEC.md` del prototip és obsolet.
- **No toquis la configuració de Wi-Fi ni d'SSH**: si es perden, no puc accedir a la Pi sense pantalla i teclat.
- Abans de modificar `/boot/firmware/config.txt` o `cmdline.txt`, fes-ne una còpia de seguretat.
- **Un problema conegut i pendent:** en algunes proves, quan tots els canals de l'ARDMX són a 0, deixaven d'arribar trames completes. Encara l'estem investigant al maquinari. Si te'l trobes, no intentis amagar-lo al programari: registra-ho (trames/s, BREAK, errors) i avisa'm.
