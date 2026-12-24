#!/bin/bash
# Prova dels talls de corrent (pas 4), des del PC (Git Bash).
#
# Ús: ./eines-proves/talls-corrent.sh [TALLS]   (per defecte 20)
#
# Abans de començar: protecció activa, el cicle de pitjor cas en marxa a l'ARDMX
# (vídeo, música i efecte) i la Pi alimentada pel convertidor de 12 V a 5 V.
#
# Per a cada tall, l'eina diu quan s'ha de tallar el corrent i quan tornar-lo a donar.
# Quan la Pi torna, comprova (sense escriure res a la Pi):
#   - que és una arrencada nova i que la protecció continua activa;
#   - que /data, /srv/ardmx-media i /etc/ardmx-media són muntats d'escriptura,
#     sense errors d'ext4 ni de la FAT d'arrencada al registre del nucli;
#   - que config.ini i els continguts són idèntics als d'abans de la primera prova;
#   - que el servei és en marxa, sense reinicis, rebent DMX i mostrant un fitxer;
#   - el temps des de l'arrencada fins a la primera trama DMX, i el throttled.
# El resultat va a eines-proves/talls-corrent-AAAAMMDD-HHMM.log (al PC).
set -u
TALLS=${1:-20}
PI=${PI:-xavier@192.168.1.105}
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=4 -o ServerAliveInterval=2 -o ServerAliveCountMax=2 "$PI")
CARREGA=60   # segons amb tota la càrrega abans de cada tall
REGISTRE="$(dirname "$0")/talls-corrent-$(date +%Y%m%d-%H%M).log"

anota() { echo "$*" | tee -a "$REGISTRE"; }
boot_id() { "${SSH[@]}" 'cat /proc/sys/kernel/random/boot_id' 2>/dev/null; }

empremta() {
    "${SSH[@]}" 'cd /data/ardmx-media && sudo find config continguts -type f -print0 | sort -z | sudo xargs -0 md5sum | md5sum | cut -c1-32'
}

comprova() {
    "${SSH[@]}" 'bash -s' <<'EOF'
ok=1
falla() { echo "  FALLA: $*"; ok=0; }
grep -q overlayroot=tmpfs /proc/cmdline || falla "protecció no activa"
for m in /data /srv/ardmx-media /etc/ardmx-media; do
    findmnt -n -o OPTIONS "$m" | grep -qE '(^|,)rw(,|$)' || falla "$m no és d'escriptura"
done
findmnt -n -o OPTIONS /boot/firmware | grep -qE '(^|,)ro(,|$)' || falla "/boot/firmware no és de només lectura"
ERR=$(sudo dmesg | grep -iE 'EXT4-fs (error|warning)|FAT-fs.*(error|not properly unmounted)|I/O error' | head -3)
[ -z "$ERR" ] || falla "nucli: $ERR"
REC=$(sudo dmesg | grep -cE 'EXT4-fs \(mmcblk0p3\): recovery complete')
FSCK=$(sudo journalctl -b -o cat --no-pager -u 'systemd-fsck@*' | grep -iE 'clean|fixed|error' | tr '\n' ' ' | cut -c1-120)
for i in $(seq 1 40); do
    systemctl is-active -q ardmx-media && [ -s /run/ardmx-media-estat/estat.json ] && \
        python3 -c 'import json,sys; e=json.load(open("/run/ardmx-media-estat/estat.json")); sys.exit(0 if e["rebut_dmx"] and e["pantalla"] not in ("carta","negre") else 1)' 2>/dev/null && break
    sleep 2
done
systemctl is-active -q ardmx-media || falla "servei no actiu"
REIN=$(systemctl show ardmx-media -p NRestarts --value)
[ "$REIN" = 0 ] || falla "el servei s'ha reiniciat $REIN cops"
E=$(python3 -c 'import json; e=json.load(open("/run/ardmx-media-estat/estat.json")); print(e["rebut_dmx"], "|", e["pantalla"], "|", e["so"])' 2>/dev/null)
case "$E" in True*) ;; *) falla "sense DMX o sense estat: $E" ;; esac
case "$E" in *"| carta |"*|*"| negre |"*) falla "pantalla: $E" ;; esac
PRIMERA=$(sudo journalctl -b -u ardmx-media -o short-monotonic --no-pager | grep -m1 "Primera trama DMX" | grep -oE '^\[ *[0-9.]+' | tr -d '[ ')
echo "  arrencada fins a la primera trama DMX: ${PRIMERA:-?} s; recuperació del diari d'ext4 a /data: $REC; fsck: ${FSCK:--}"
echo "  estat: $E; $(vcgencmd get_throttled)"
[ $ok = 1 ] && echo "  RESULTAT: correcte" || echo "  RESULTAT: AMB ERRORS"
EOF
}

anota "# Prova de $TALLS talls de corrent, $(date '+%d/%m/%Y %H:%M')"
BOOT=$(boot_id)
[ -n "$BOOT" ] || { echo "No puc connectar amb la Pi ($PI)." >&2; exit 1; }
"${SSH[@]}" 'grep -q overlayroot=tmpfs /proc/cmdline' || { echo "La protecció no és activa: activa-la abans de la prova." >&2; exit 1; }
REF=$(empremta)
anota "Empremta de config.ini i continguts: $REF"
anota "Comprovació inicial:"
comprova | tee -a "$REGISTRE"
CORRECTES=0

for N in $(seq 1 "$TALLS"); do
    anota ""
    echo "Tall $N/$TALLS: deixo $CARREGA s amb tota la càrrega..."
    sleep "$CARREGA"
    anota "Tall $N/$TALLS ($(date +%H:%M:%S)): >>> TALLA EL CORRENT ARA (12 V) <<<"
    while [ "$(boot_id)" = "$BOOT" ]; do sleep 2; done
    echo "   La Pi ja no respon. Espera uns 10 s i >>> TORNA A DONAR CORRENT <<<"
    INICI=$(date +%s)
    NOU=""
    until [ -n "$NOU" ] && [ "$NOU" != "$BOOT" ]; do
        sleep 3
        NOU=$(boot_id)
        if [ $(( $(date +%s) - INICI )) -gt 300 ]; then
            anota "   La Pi no ha tornat en 5 minuts: aturo la prova."
            exit 1
        fi
    done
    BOOT=$NOU
    anota "   La Pi torna a respondre ($(( $(date +%s) - INICI )) s des del tall)."
    SORT=$(comprova)
    E=$(empremta)
    [ "$E" = "$REF" ] || SORT="$SORT
  FALLA: config.ini o continguts han canviat ($E)
  RESULTAT: AMB ERRORS"
    anota "$SORT"
    echo "$SORT" | grep -q "RESULTAT: correcte" && ! echo "$SORT" | grep -q "AMB ERRORS" && CORRECTES=$((CORRECTES + 1))
done

anota ""
anota "# Fi: $(date '+%d/%m/%Y %H:%M'). Talls correctes: $CORRECTES/$TALLS"
