#!/usr/bin/env bash
# SnowSMP - instalator serwera (Ubuntu 24.04, Minecraft 1.21.1 NeoForge)
# Uzycie (z katalogu repo): bash install.sh   (opcje: DIR=/opt/snowsmp RAM=8G)
set -euo pipefail
DIR="${DIR:-/opt/snowsmp}"; RAM="${RAM:-8G}"; MC=1.21.1
UA="SnowSMP-installer/0.1"

apt-get update
apt-get install -y openjdk-21-jre-headless curl tmux python3
mkdir -p "$DIR/mods" && cd "$DIR"

# NeoForge: najnowsza wersja z linii 21.1.x
NF=$(curl -fsSL https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml \
  | grep -oE '<version>21\.1\.[0-9]+</version>' | sed -E 's/<[^>]+>//g' | sort -V | tail -1)
echo "NeoForge $NF"
curl -fL -o nf.jar "https://maven.neoforged.net/releases/net/neoforged/neoforge/$NF/neoforge-$NF-installer.jar"
java -jar nf.jar --installServer

# Mody: ta sama lista co paczka graczy (tools/mrpack.py), bez modow tylko klienckich
REPO="$(cd "$(dirname "$0")" && pwd)"
(cd "$REPO" && python3 tools/mrpack.py)
python3 "$REPO/tools/install_mods.py" "$REPO/SnowSMP.mrpack" "$DIR/mods" server

echo "-Xms$RAM -Xmx$RAM" > user_jvm_args.txt
[[ -f server.properties ]] || cat > server.properties <<P
motd=SnowSMP
max-players=12
difficulty=normal
pvp=true
white-list=true
enforce-whitelist=true
view-distance=8
simulation-distance=6
spawn-protection=0
server-port=25565
P
read -rp "Akceptujesz EULA Minecrafta (https://aka.ms/MinecraftEULA)? [t/N] " a
[[ "$a" == t ]] && echo "eula=true" > eula.txt

echo "Gotowe. Start: cd $DIR && tmux new -s snow ./run.sh nogui"
if ((${#MISSING[@]})); then echo "NIE POBRANO: ${MISSING[*]}"; fi
