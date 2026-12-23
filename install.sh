#!/usr/bin/env bash
set -e

if [[ $EUID -ne 0 ]]; then
    echo "Executa: sudo ./install.sh"
    exit 1
fi

# ffmpeg: ffprobe mesura la durada dels continguts (llista per a l'app).
# Només s'executa apt-get si falta algun paquet: amb el servei en marxa, l'apt-get
# deixa la Zero 2W sense memòria lliure i després l'mpv triga molt a arrencar.
# overlayroot: protecció de només lectura del sistema (pas 4, ardmx-media-proteccio).
PAQUETS="python3-serial mpv ffmpeg overlayroot"
FALTEN=""
for PAQUET in $PAQUETS; do
    [[ $(dpkg-query -W -f='${db:Status-Abbrev}' "$PAQUET" 2>/dev/null) == ii* ]] || FALTEN="$FALTEN $PAQUET"
done
if [[ -n "$FALTEN" ]]; then
    echo "Instal·lo:$FALTEN"
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y $PAQUETS
else
    echo "Paquets ja instal·lats: $PAQUETS"
fi

install -d -m 0755 /opt/ardmx-media
install -d -m 0755 /opt/ardmx-media/src
# Carpetes de continguts: propietat de l'usuari que fa sudo, per poder-hi copiar per scp
PROPIETARI="${SUDO_USER:-root}"
install -d -m 0755 /srv/ardmx-media
install -d -m 0775 -o "$PROPIETARI" -g "$PROPIETARI" \
    /srv/ardmx-media/visual /srv/ardmx-media/audio /srv/ardmx-media/efectes
install -d -m 0755 /etc/ardmx-media
install -d -m 0755 /var/lib/ardmx-media
install -d -m 0755 /run/ardmx-media

cp -a src/ /opt/ardmx-media/
if [[ -f carta.png ]]; then
    install -m 0644 carta.png /opt/ardmx-media/carta.png
elif [[ -f assets/carta.png ]]; then
    install -m 0644 assets/carta.png /opt/ardmx-media/carta.png
else
    echo "No trobo carta.png (arrel o assets/)."
    exit 1
fi
if [[ -f logo.png ]]; then
    install -m 0644 logo.png /opt/ardmx-media/logo.png
elif [[ -f assets/logo.png ]]; then
    install -m 0644 assets/logo.png /opt/ardmx-media/logo.png
fi
cp -a systemd/ardmx-media.service /etc/systemd/system/ardmx-media.service
install -m 0755 tools/ardmx-media-monitor /usr/local/bin/ardmx-media-monitor
install -m 0755 tools/ardmx-media-ctl /usr/local/bin/ardmx-media-ctl
install -m 0755 tools/ardmx-media-proteccio /usr/local/bin/ardmx-media-proteccio
# Pas 4: intercanvi només en zram (s'aplica en reiniciar) i registre en memòria limitat.
install -D -m 0644 sistema/swap-80-ardmx.conf /etc/rpi/swap.conf.d/80-ardmx.conf
install -D -m 0644 sistema/journald-80-ardmx.conf /etc/systemd/journald.conf.d/80-ardmx.conf
systemctl restart systemd-journald
# Feines periòdiques que escriuen molt a l'arrel (amb la protecció, a la memòria):
# actualitzacions automàtiques de l'apt, índex del manual i còpia diària de l'estat del dpkg
# (/var/backups). Les actualitzacions es fan a mà.
systemctl disable --now apt-daily.timer apt-daily-upgrade.timer man-db.timer dpkg-db-backup.timer 2>/dev/null || true
# So pel DAC PCM5102A amb mescla (pas 6).
install -D -m 0644 alsa/60-ardmx-media.conf /etc/alsa/conf.d/60-ardmx-media.conf
# Les unitats ardmx-weston i ardmx-video es deixen instal·lades (rollback), però desactivades.

if [[ ! -e /etc/ardmx-media/config.ini ]]; then
    cat > /etc/ardmx-media/config.ini <<'EOF'
[dmx]
adreca = 451

[so]
sortida = i2s

[general]
carpeta = /srv/ardmx-media

[pantalla]
carta_sense_dmx = 5
EOF
fi

systemctl daemon-reload
systemctl disable --now ardmx-video.service 2>/dev/null || true
systemctl disable --now ardmx-weston.service 2>/dev/null || true
systemctl enable ardmx-media.service
systemctl restart ardmx-media.service

echo "ARDMX Media instal·lat i en marxa."
echo "Estat: systemctl status ardmx-media.service"
