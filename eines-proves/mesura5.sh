#!/bin/bash
# Mesura de N segons: memòria, imatges perdudes, overruns de la UART, canals i fosos.
N=${1:-300}
cd /var/tmp
oe() { sudo cat /proc/tty/driver/ttyAMA | grep -o "oe:[0-9]*" | cut -d: -f2; }
O0=$(oe); T0=$(date "+%Y-%m-%d %H:%M:%S")
TH0=$(vcgencmd get_throttled)
(sudo python3 canals_log.py $N > canals.log) &
(for i in $(seq 1 $((N / 2))); do vcgencmd measure_temp | grep -o "[0-9.]*"; sleep 2; done > temps.log) &
sudo python3 pitjor_cas.py $N | grep -A9 "^--- resum"
wait
echo "overruns UART: $(( $(oe) - O0 ))"
echo "temperatura: màx. $(sort -n temps.log | tail -1) °C, mín. $(sort -n temps.log | head -1) °C"
echo "throttled abans: $TH0  després: $(vcgencmd get_throttled)"
echo "--- canvis de canals de selecció (451, 456, 460):"
grep -oE "canals canviats \[[0-9, ]*\]" canals.log | sort | uniq -c
echo "--- valors de 456 i 460 vistos:"
awk -F'crus \\[' '{split($2,a,", "); print "456=" a[6], "460=" a[10]}' canals.log | sort | uniq -c
echo "--- avisos i fosos:"
sudo journalctl -u ardmx-media --since "$T0" -o cat --no-pager | grep -E "Fos d.imatge|inexistent|WARN|ERROR" | sed 's/^[0-9-]* //' | cut -c1-200
