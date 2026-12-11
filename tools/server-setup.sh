#!/usr/bin/env bash
# SnowSMP - instalacja serwera w czystym Ubuntu 24.04 (kontener LXC z tools/proxmox.sh albo zwykly VPS).
#   curl -fsSL https://raw.githubusercontent.com/Wojase/snowsmp-test/main/tools/server-setup.sh | bash
# Zmienne: HEAP=5G (pamiec dla Javy), DIR=/opt/snowsmp, NICKI="Nick1 Nick2" (whitelista), PLAYIT=1, SYSTEMD=1
# Uruchamiajac akceptujesz EULA Minecrafta: https://aka.ms/MinecraftEULA
set -euo pipefail
REPO="Wojase/snowsmp-test"
REL="https://github.com/$REPO/releases/latest/download"
RAW="https://raw.githubusercontent.com/$REPO/main"
NEOFORGE="21.1.268"
DIR="${DIR:-/opt/snowsmp}"
HEAP="${HEAP:-5G}"
NICKI="${NICKI:-}"
ONLINE="${ONLINE:-false}"   # false = konta bez Microsoftu, logowanie przez /register i /login
PLAYIT="${PLAYIT:-1}"
SYSTEMD="${SYSTEMD:-1}"
export DEBIAN_FRONTEND=noninteractive

echo "==> Pakiety (Java 21, Python)"
apt-get update -qq
apt-get install -y -qq openjdk-21-jre-headless curl ca-certificates python3 tar gzip sudo gnupg >/dev/null

id mc >/dev/null 2>&1 || useradd -r -m -d "$DIR" -s /bin/bash mc
mkdir -p "$DIR/mods"
cd "$DIR"

echo "==> NeoForge $NEOFORGE"
if [[ ! -f run.sh ]]; then
  curl -fsSL -o nf-installer.jar "https://maven.neoforged.net/releases/net/neoforged/neoforge/$NEOFORGE/neoforge-$NEOFORGE-installer.jar"
  java -jar nf-installer.jar --installServer >/dev/null
  rm -f nf-installer.jar nf-installer.jar.log
fi

echo "==> Mody (paczka SnowSMP + mod SnowSMP)"
curl -fsSL -o SnowSMP.mrpack "$REL/SnowSMP.mrpack"
curl -fsSL -o /tmp/install_mods.py "$RAW/tools/install_mods.py"
python3 /tmp/install_mods.py SnowSMP.mrpack mods server
curl -fsSL -o mods/snowsmp.jar "$REL/snowsmp.jar"
# tylko na serwerze (gracze nic nie instaluja): logowanie /register /login i skiny w trybie offline
curl -fsSL -o mods/SimpleLogin-NeoForge.jar "https://cdn.modrinth.com/data/Gh3tnMca/versions/WFMZK8jK/SimpleLogin-Universal-NeoForge-1.17.0.jar"
curl -fsSL -o mods/skinrestorer-neoforge.jar "https://cdn.modrinth.com/data/ghrZDhGW/versions/VW4OYPBP/skinrestorer-2.11.1%2B1.21-neoforge.jar"

echo "==> Mapa 'alpy'"
if [[ ! -d world/region ]]; then
  curl -fsSL "$REL/swiat-alpy.tar.gz" | tar xz
else
  echo "    swiat juz jest - zostawiam"
fi

echo "==> Konfiguracja"
RCON_PASS="$(cat rcon.pass 2>/dev/null || head -c 18 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 20)"
echo "$RCON_PASS" > rcon.pass && chmod 600 rcon.pass
if [[ ! -f server.properties ]]; then
  cat > server.properties <<P
motd=§b❄ SnowSMP ❄ §fWesółych Świąt!
max-players=12
difficulty=normal
pvp=true
online-mode=$ONLINE
white-list=false
enforce-whitelist=false
view-distance=8
simulation-distance=6
spawn-protection=0
server-port=25565
level-name=world
enable-rcon=true
rcon.port=25575
rcon.password=$RCON_PASS
sync-chunk-writes=false
P
fi
echo "eula=true" > eula.txt
cat > user_jvm_args.txt <<J
-Xms$HEAP
-Xmx$HEAP
-XX:+UseG1GC
-XX:+ParallelRefProcEnabled
-XX:MaxGCPauseMillis=200
-XX:+UnlockExperimentalVMOptions
-XX:+DisableExplicitGC
-XX:G1NewSizePercent=30
-XX:G1MaxNewSizePercent=40
-XX:G1HeapRegionSize=8M
-XX:G1ReservePercent=20
-XX:InitiatingHeapOccupancyPercent=15
J

# komendy konsoli bez wchodzenia do serwera: mc-cmd "whitelist add Nick"
cat > /usr/local/bin/mc-cmd <<'PY'
#!/usr/bin/env python3
import socket, struct, sys
d = "/opt/snowsmp"
pw = open(d + "/rcon.pass").read().strip()
def pkt(s, kind, body):
    p = struct.pack("<ii", 1, kind) + body.encode() + b"\0\0"
    s.sendall(struct.pack("<i", len(p)) + p)
    n = struct.unpack("<i", s.recv(4))[0]
    data = b""
    while len(data) < n:
        data += s.recv(n - len(data))
    return data[8:-2].decode(errors="replace")
try:
    s = socket.create_connection(("127.0.0.1", 25575), timeout=10)
except OSError:
    sys.exit("Serwer nie odpowiada (jeszcze sie uruchamia? sprawdz: journalctl -u snowsmp -f)")
pkt(s, 3, pw)
print(pkt(s, 2, " ".join(sys.argv[1:]) or "list"))
PY
sed -i "s#/opt/snowsmp#$DIR#" /usr/local/bin/mc-cmd
chmod +x /usr/local/bin/mc-cmd
chown -R mc:mc "$DIR"

# codzienna kopia swiata (06:00 czasu PL = 05:00 UTC), trzymane 7 ostatnich: /opt/snowsmp/backups
apt-get install -y -qq cron >/dev/null
cat > /usr/local/bin/snowsmp-backup <<B
#!/bin/bash
set -e
D=$DIR; K=\$D/backups; mkdir -p \$K
/usr/local/bin/mc-cmd save-off >/dev/null 2>&1 || true
/usr/local/bin/mc-cmd "save-all flush" >/dev/null 2>&1 || true
sleep 5
tar czf \$K/world-\$(date +%F-%H%M).tar.gz -C \$D world config/SimpleLogin
/usr/local/bin/mc-cmd save-on >/dev/null 2>&1 || true
ls -1t \$K/world-*.tar.gz | tail -n +8 | xargs -r rm -f
B
chmod +x /usr/local/bin/snowsmp-backup
echo "0 5 * * * root /usr/local/bin/snowsmp-backup" > /etc/cron.d/snowsmp-backup
if [[ "$SYSTEMD" == 1 ]]; then
  echo "==> Usluga systemd 'snowsmp' (start z systemem, restart po awarii)"
  cat > /etc/systemd/system/snowsmp.service <<S
[Unit]
Description=SnowSMP Minecraft
After=network-online.target
Wants=network-online.target

[Service]
User=mc
WorkingDirectory=$DIR
ExecStart=/bin/bash $DIR/run.sh nogui
Restart=on-failure
RestartSec=20
TimeoutStopSec=180
KillSignal=SIGTERM
SuccessExitStatus=0 1 130 143

[Install]
WantedBy=multi-user.target
S
  systemctl daemon-reload
  systemctl enable --now snowsmp
fi

if [[ "$PLAYIT" == 1 ]]; then
  echo "==> playit.gg"
  if ! command -v playit >/dev/null; then
    curl -fsSL https://packages.playit.gg/install.sh | bash -s -- -y >/dev/null
  fi
  [[ "$SYSTEMD" == 1 ]] && systemctl enable --now playit || true
fi

if [[ "$SYSTEMD" == 1 ]]; then
  echo "==> Czekam az serwer wstanie (pierwszy start 2-4 min, potem samo buduje sie metro)..."
  for i in $(seq 1 120); do
    if /usr/local/bin/mc-cmd list >/dev/null 2>&1; then break; fi
    sleep 5
  done
  if /usr/local/bin/mc-cmd list >/dev/null 2>&1; then
    for n in $NICKI; do /usr/local/bin/mc-cmd whitelist add "$n"; done
    echo "    Serwer dziala: $(/usr/local/bin/mc-cmd list)"
  else
    echo "    Serwer jeszcze nie odpowiada - podglad logu: journalctl -u snowsmp -f"
  fi
fi

cat <<INFO

=====================================================================
 SnowSMP zainstalowany w $DIR
   status / log:     systemctl status snowsmp   |   journalctl -u snowsmp -f
   komendy:          mc-cmd list   |   mc-cmd whitelist add Nick   |   mc-cmd op Nick
   restart / stop:   systemctl restart snowsmp  |   systemctl stop snowsmp
   backup swiata:    systemctl stop snowsmp && tar czf /root/world-\$(date +%F).tgz -C $DIR world && systemctl start snowsmp
=====================================================================
INFO
