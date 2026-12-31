#!/bin/sh
# Costruisce dist/teleport-linux_<ver>_all.deb con dentro Teleport portatile (.pyz)
set -eu
cd "$(dirname "$0")"
V=$(sed -n 's/^Version: //p' pkg/DEBIAN/control)
L=pkg/usr/lib/teleport-linux
# la versione nel programma deve essere quella del pacchetto (serve all'aggiornamento tra PC)
grep -qx "VERSIONE_APP = \"$V\"" "$L/engine.py" || { echo "VERSIONE_APP in engine.py diversa da $V" >&2; exit 1; }
mkdir -p dist
S=$(mktemp -d)
cp portatile/__main__.py "$L/engine.py" "$L/tr.py" "$L/app.py" "$L/vm-sistema" "$S/"
cp pkg/usr/share/icons/hicolor/128x128/apps/teleport-linux.png pkg/usr/share/icons/hicolor/128x128/apps/teleport-linux-logo.png "$S/"
cp "$L/inizio.ogg" "$L/fine.ogg" "$L/banner.jpg" "$L/arturo-project.png" "$L/pinguino-logo.png" "$L/vortice-logo.png" "$L/intro-video.jpg" "$S/"
find "$S" -exec touch -d @1765929600 {} +
python3 -m zipapp "$S" -o "$L/teleport-linux-portatile.pyz" -p "/usr/bin/env python3" -c
chmod 644 "$L/teleport-linux-portatile.pyz"
cp "$L/teleport-linux-portatile.pyz" dist/teleport-linux.pyz
rm -rf "${S:?}"
find pkg -name __pycache__ -prune -exec rm -rf {} +
chmod 755 pkg/usr/bin/teleport-linux "$L"/porta-firewall "$L"/wifi-sveglio "$L"/installa-pacchetti "$L"/vm-sistema "$L"/installa-disco-vm "$L"/aggiorna-teleport
dpkg-deb --root-owner-group -Zxz --build pkg "dist/teleport-linux_${V}_all.deb" >/dev/null
rm -f "$L/teleport-linux-portatile.pyz"
cd dist && sha256sum "teleport-linux_${V}_all.deb" teleport-linux.pyz | tee SHA256SUMS
