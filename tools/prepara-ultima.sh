#!/bin/sh
# Prepara releases/ULTIMA.json (e la firma) per l'aggiornamento automatico di Teleport.
# Uso: tools/prepara-ultima.sh VERSIONE [CHIAVE_PRIVATA.pem]
# La chiave privata NON sta nel repository: passala come percorso (o con TELEPORT_CHIAVE).
set -eu
cd "$(dirname "$0")/.."
V="$1"
K="${2:-${TELEPORT_CHIAVE:-}}"
DEB="releases/$V/teleport-linux_${V}_all.deb"
[ -f "$DEB" ] || { echo "manca $DEB" >&2; exit 1; }
SHA=$(sha256sum "$DEB" | cut -d' ' -f1)
python3 -I - "$V" "$DEB" "$SHA" > releases/ULTIMA.json <<'PY'
import json, sys
v, deb, sha = sys.argv[1:4]
print(json.dumps({"versione": v, "deb": deb, "sha256": sha}, ensure_ascii=False))
PY
if [ -n "$K" ]; then
  openssl pkeyutl -sign -inkey "$K" -rawin -in releases/ULTIMA.json -out releases/ULTIMA.json.sig
  openssl pkeyutl -verify -pubin -inkey pkg/usr/lib/teleport-linux/chiave-aggiornamenti.pem -rawin \
    -in releases/ULTIMA.json -sigfile releases/ULTIMA.json.sig
else
  echo "attenzione: nessuna chiave, ULTIMA.json non firmato" >&2
  rm -f releases/ULTIMA.json.sig
fi
cat releases/ULTIMA.json
