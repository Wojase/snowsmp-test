#!/usr/bin/env bash
# SnowSMP na Proxmoxie - odpal jako root na hoscie Proxmox:
#   bash <(curl -fsSL https://raw.githubusercontent.com/Wojase/snowsmp-test/main/tools/proxmox.sh)
# Tworzy kontener LXC (Ubuntu 24.04, 4 rdzenie, 7 GB RAM, 24 GB dysku), stawia w nim serwer i playit.gg.
# Zmienne: CTID, RAM_MB=7168, HEAP=5G, CORES=4, DISK_GB=24, BRIDGE=vmbr0, STORAGE, NICKI="Nick1 Nick2"
set -euo pipefail
RAW="https://raw.githubusercontent.com/Wojase/snowsmp-test/main"
CTID="${CTID:-$(pvesh get /cluster/nextid)}"
RAM_MB="${RAM_MB:-7168}"
HEAP="${HEAP:-5G}"
CORES="${CORES:-4}"
DISK_GB="${DISK_GB:-24}"
BRIDGE="${BRIDGE:-vmbr0}"
NICKI="${NICKI:-}"
STORAGE="${STORAGE:-$(pvesm status -content rootdir | awk 'NR>1 && $3=="active" {print $1; exit}')}"
TSTORE="${TSTORE:-$(pvesm status -content vztmpl | awk 'NR>1 && $3=="active" {print $1; exit}')}"
[[ -n "$STORAGE" && -n "$TSTORE" ]] || { echo "Nie znalazlem magazynu na kontenery/szablony (pvesm status)"; exit 1; }

echo "==> Szablon Ubuntu 24.04"
pveam update >/dev/null
TPL="$(pveam available --section system | awk '/ubuntu-24\.04-standard/ {print $2}' | sort -V | tail -1)"
[[ -n "$TPL" ]] || { echo "Brak szablonu ubuntu-24.04 w pveam available"; exit 1; }
pveam list "$TSTORE" | grep -q "$TPL" || pveam download "$TSTORE" "$TPL"

echo "==> Kontener $CTID: ${CORES} rdzenie, ${RAM_MB} MB RAM, ${DISK_GB} GB na $STORAGE"
pct create "$CTID" "$TSTORE:vztmpl/$TPL" \
  --hostname snowsmp --cores "$CORES" --memory "$RAM_MB" --swap 1024 \
  --rootfs "$STORAGE:$DISK_GB" --net0 "name=eth0,bridge=$BRIDGE,ip=dhcp" \
  --unprivileged 1 --features nesting=1 --onboot 1 --start 1

echo "==> Czekam na siec w kontenerze"
for i in $(seq 1 60); do
  pct exec "$CTID" -- getent hosts github.com >/dev/null 2>&1 && break
  sleep 2
done
pct exec "$CTID" -- getent hosts github.com >/dev/null || { echo "Kontener nie ma internetu (DHCP na $BRIDGE?)"; exit 1; }

echo "==> Instalacja serwera w kontenerze (kilka minut)"
pct exec "$CTID" -- bash -c "apt-get update -qq && apt-get install -y -qq curl ca-certificates >/dev/null && \
  curl -fsSL $RAW/tools/server-setup.sh | HEAP='$HEAP' NICKI='$NICKI' bash"

cat <<INFO

=====================================================================
 Kontener $CTID gotowy. Teraz playit.gg (raz):
   pct exec $CTID -- playit setup
 -> otworz link, zaloguj sie, potem na playit.gg dodaj tunel
    "Minecraft Java" na adres 127.0.0.1:25565. Adres tunelu dajesz kolegom.
 Wejscie do kontenera:  pct enter $CTID
 Komendy serwera:       pct exec $CTID -- /usr/local/bin/mc-cmd whitelist add Nick
=====================================================================
INFO
