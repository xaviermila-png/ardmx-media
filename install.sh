#!/usr/bin/env bash
set -e

if [[ $EUID -ne 0 ]]; then
    echo "Executa: sudo ./install.sh"
    exit 1
fi

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y python3-pil python3-serial mpv weston seatd

install -d -m 0755 /opt/ardmx-media
install -d -m 0755 /opt/ardmx-media/src
install -d -m 0755 /srv/ardmx-media/clips
install -d -m 0755 /srv/ardmx-media/efectes
install -d -m 0755 /etc/ardmx-media
install -d -m 0755 /var/lib/ardmx-media
install -d -m 0755 /run/ardmx-media

cp -a src/ /opt/ardmx-media/
cp -a logo.png carta.png /opt/ardmx-media/
cp -a systemd/ardmx-media.service /etc/systemd/system/ardmx-media.service
cp -a systemd/ardmx-weston.service /etc/systemd/system/ardmx-weston.service

if [[ ! -e /etc/ardmx-media/config.ini ]]; then
    cat > /etc/ardmx-media/config.ini <<'EOF'
[dmx]
adreca = 1

[so]
sortida = hdmi

[general]
carpeta = /srv/ardmx-media

[pantalla]
carta_sense_dmx = 5
EOF
fi

systemctl daemon-reload
systemctl disable --now ardmx-video.service 2>/dev/null || true
systemctl enable ardmx-weston.service
systemctl enable ardmx-media.service

echo "ARDMX Media instal·lat. Reinicia el servei amb:"
echo "sudo systemctl restart ardmx-media.service"
