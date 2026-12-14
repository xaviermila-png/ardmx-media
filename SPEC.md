# Especificació inicial — ARDMX Media

## Objectiu

Construir un reproductor DMX compacte per Raspberry Pi que, segons els canals rebuts, mostra vídeo, reproduirà so o deixa una pantalla blava en espera.

## Hardware inicial

- Raspberry Pi Zero 2 W.
- UART MAX3485 a `/dev/serial0` / `/dev/ttyAMA0`.
- Pantalla HDMI 1920x1080 o compatible.
- USB per carregar vídeos i configuració.
- PCM5102A I2S com a sortida de línia per amplificador, en fase posterior.
- Bluetooth per a l'app de configuració, en fase posterior.

## Receptor DMX

- Velocitat 250000 baud.
- Format 8N2.
- Detecció de BREAK i START Code.
- Canal base configurable.
- Comptadors de bytes, BREAK, trames, errors i descartades.
- L'accés UART és exclusiu: només un procés pot obrir `/dev/serial0`.

## Modes actuals validats

- Canal base `0`: pantalla blava i sense vídeo.
- Canal base `1..N`: vídeo segons la posició alfabètica de `~/videos`.
- El vídeo es reprodueix en bucle amb `mpv` i hardware decode V4L2M2M.
- Weston opera en mode kiosk sobre HDMI.
- Tots els serveis s'active automàticament després d'un reinici físic.

## Modes previstos

- Vídeo amb so.
- So sense vídeo.
- Vídeo sense so.
- Standby amb pantalla blava.
- Selecció mitjançant mapes configurables per escenes, no només nombres alfabètics.
- USB com a origen de clips i fitxers d'audio.
- PCM5102A com a sortida predeterminada de PipeWire/ALSA.
- App Bluetooth per editar mapes i paràmetres.

## Persistència i arrencada

- `ardmx-weston.service`: compositor HDMI.
- `ardmx-video.service`: seleccionador DMX i reproductor.
- Restart automàtic dels processos.
- Configuració conservada dins de Git i paràmetres externs a una configuració editable.

## Aplicació Bluetooth

- Escaneig i connexió BLE al dispositiu ARDMX Media.
- Selecció de directori o USB.
- Llista de vídeos i pistes d'audio.
- Mapeig DMX d'escenes i canals.
- Configuració de volum i sortida HDMI/I2S.
- Diagnostics: UART, USB, vídeo, sortida d'audio i estat del servei.

## Criteri de finalització de la primera versió

- Reinici físic sense intervenció humana.
- HDMI sense login ni barra.
- Standby visual distintiu.
- Vídeo i so segons DMX.
- Connexió USB persistent.
- Sortida PCM5102A validada.
- Configuració accessible per app Bluetooth.
