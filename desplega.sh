#!/bin/bash
# Desplega el projecte a la Pi des del PC (Git Bash) i executa install.sh.
#
#   ./desplega.sh            desplega el commit actual (HEAD)
#   ARDMX_PI=xavier@192.168.1.105 ./desplega.sh
#
# Si la protecció de només lectura està activa, la desactiva, reinicia,
# instal·la, la torna a activar i reinicia, perquè la instal·lació quedi
# desada a la targeta i no a la memòria.
set -euo pipefail
cd "$(dirname "$0")"

PI="${ARDMX_PI:-}"
if [ -z "$PI" ]; then
    for candidat in xavier@192.168.1.105 xavier@ardmxvideo.local; do
        if ssh -o BatchMode=yes -o ConnectTimeout=5 "$candidat" true 2>/dev/null; then
            PI="$candidat"
            break
        fi
    done
fi
[ -n "$PI" ] || { echo "No trobo la Pi per SSH." >&2; exit 1; }
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=8 "$PI")
echo "Pi: $PI"

if [ -n "$(git status --porcelain -- src tools systemd alsa install.sh carta.png)" ]; then
    echo "Avís: hi ha canvis sense commit; es desplega HEAD ($(git rev-parse --short HEAD))."
fi

espera_reinici() {
    local abans="$1"
    echo -n "Esperant que la Pi torni"
    sleep 15
    for _ in $(seq 1 60); do
        local ara
        ara=$("${SSH[@]}" 'cat /proc/sys/kernel/random/boot_id' 2>/dev/null || true)
        if [ -n "$ara" ] && [ "$ara" != "$abans" ]; then
            echo " fet."
            return 0
        fi
        echo -n "."
        sleep 5
    done
    echo
    echo "La Pi no ha tornat en 5 minuts." >&2
    exit 1
}

reinicia() {
    local boot
    boot=$("${SSH[@]}" 'cat /proc/sys/kernel/random/boot_id')
    "${SSH[@]}" 'sudo systemctl reboot' || true
    espera_reinici "$boot"
}

proteccio_ara() {
    "${SSH[@]}" 'grep -q overlayroot=tmpfs /proc/cmdline && echo activa || echo inactiva'
}

PROTEGIDA=$(proteccio_ara)
if [ "$PROTEGIDA" = activa ]; then
    echo "Protecció de només lectura activa: la desactivo i reinicio."
    "${SSH[@]}" 'sudo ardmx-media-proteccio desactiva'
    reinicia
    [ "$(proteccio_ara)" = inactiva ] || { echo "La protecció continua activa; no instal·lo." >&2; exit 1; }
fi

echo "Copiant $(git rev-parse --short HEAD) i instal·lant..."
git archive HEAD | "${SSH[@]}" 'mkdir -p ~/ardmx-media && tar -x -C ~/ardmx-media && cd ~/ardmx-media && python3 -m py_compile src/ardmx_media/*.py && sudo ./install.sh' | tail -5
"${SSH[@]}" 'sync'

if [ "$PROTEGIDA" = activa ]; then
    echo "Torno a activar la protecció i reinicio."
    "${SSH[@]}" 'sudo ardmx-media-proteccio activa'
    reinicia
    [ "$(proteccio_ara)" = activa ] || { echo "Atenció: la protecció no s'ha activat." >&2; exit 1; }
fi

"${SSH[@]}" 'systemctl is-active ardmx-media; ardmx-media-proteccio estat'
echo "Desplegament acabat."
