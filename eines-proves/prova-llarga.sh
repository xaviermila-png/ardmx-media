#!/bin/bash
# Prova llarga de memòria: cada INTERVAL segons escriu una línia amb el mínim de memòria
# disponible de l'interval (mostrejat cada segon a /proc/meminfo, sense consultar l'mpv),
# la mida de la capa superior de l'overlay i del registre, l'intercanvi, els fosos i les
# imatges perdudes (del registre del servei), els overruns de la UART, la temperatura
# màxima, el throttled i els reinicis del servei.
#
# Ús: sudo systemd-run --unit=ardmx-prova-llarga bash prova-llarga.sh HORES [INTERVAL]
# El resultat va a /data/ardmx-media/proves/prova-llarga.log (fora de l'overlay).
HORES=${1:-8}
INTERVAL=${2:-1800}
SORTIDA=/data/ardmx-media/proves/prova-llarga.log
mkdir -p "$(dirname "$SORTIDA")"

disponible() { awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo; }
oe() { grep -o "oe:[0-9]*" /proc/tty/driver/ttyAMA | cut -d: -f2; }
mida() { [ -d "$1" ] && du -sm "$1" 2>/dev/null | cut -f1 || echo -; }

{
    echo "# Prova llarga, $(date '+%d/%m/%Y %H:%M'), $(uptime -p), protecció: $(grep -q overlayroot=tmpfs /proc/cmdline && echo activa || echo inactiva)"
    echo "# hora  disp_min_MB  disp_ara_MB  overlay_MB  registre_MB  run_MB  swap_MB  zram_ram_MB  fosos  perdudes_fosos  overruns  temp_max  throttled  reinicis"
} >> "$SORTIDA"

FI=$(( $(date +%s) + HORES * 3600 ))
while [ "$(date +%s)" -lt "$FI" ]; do
    INICI=$(date '+%Y-%m-%d %H:%M:%S')
    O0=$(oe)
    MIN=100000
    TMAX=0
    LIMIT=$(( $(date +%s) + INTERVAL ))
    while [ "$(date +%s)" -lt "$LIMIT" ]; do
        D=$(disponible)
        [ "$D" -lt "$MIN" ] && MIN=$D
        T=$(vcgencmd measure_temp | grep -o "[0-9]*\.[0-9]*" | cut -d. -f1)
        [ "${T:-0}" -gt "$TMAX" ] && TMAX=$T
        sleep 1
    done
    SWAP=$(awk '/^SwapTotal:/{t=$2} /^SwapFree:/{f=$2} END{print int((t-f)/1024)}' /proc/meminfo)
    ZRAM=$(awk '{print int($3/1048576)}' /sys/block/zram0/mm_stat)
    REG=$(journalctl --disk-usage 2>/dev/null | grep -o "[0-9.]*[KMG]" | head -1)
    RUN=$(df -m /run | awk 'NR==2{print $3}')
    FOSOS=$(journalctl -u ardmx-media --since "$INICI" -o cat --no-pager | grep -c "Fos d'imatge")
    PERDUDES=$(journalctl -u ardmx-media --since "$INICI" -o cat --no-pager | grep "Fos d'imatge" \
        | sed -E 's/.*perdudes ([0-9]+)/\1/' | awk '{s+=$1} END{print s+0}')
    printf "%s  %4d  %4d  %4s  %5s  %4s  %4d  %4d  %4d  %5d  %4d  %3d  %s  %s\n" \
        "$(date '+%H:%M')" "$MIN" "$(disponible)" "$(mida /media/root-rw/overlay)" "$REG" "$RUN" \
        "$SWAP" "$ZRAM" "$FOSOS" "$PERDUDES" "$(( $(oe) - O0 ))" "$TMAX" \
        "$(vcgencmd get_throttled | cut -d= -f2)" "$(systemctl show ardmx-media -p NRestarts --value)" \
        >> "$SORTIDA"
done
echo "# Fi: $(date '+%d/%m/%Y %H:%M')" >> "$SORTIDA"
