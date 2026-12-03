#!/usr/bin/env bash
# SnowSMP - instalator serwera (Ubuntu 24.04, Minecraft 1.21.1 NeoForge)
# Uzycie: bash install.sh   (opcje: DIR=/opt/snowsmp RAM=8G)
set -euo pipefail
DIR="${DIR:-/opt/snowsmp}"; RAM="${RAM:-8G}"; MC=1.21.1
UA="SnowSMP-installer/0.1"

apt-get update
apt-get install -y openjdk-21-jre-headless curl jq tmux
mkdir -p "$DIR/mods" && cd "$DIR"

# NeoForge: najnowsza wersja z linii 21.1.x
NF=$(curl -fsSL https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml \
  | grep -oE '<version>21\.1\.[0-9]+</version>' | sed -E 's/<[^>]+>//g' | sort -V | tail -1)
echo "NeoForge $NF"
curl -fL -o nf.jar "https://maven.neoforged.net/releases/net/neoforged/neoforge/$NF/neoforge-$NF-installer.jar"
java -jar nf.jar --installServer

declare -A DONE; MISSING=()
get_mod() { # $1 = slug albo id projektu na Modrinth
  [[ -n "${DONE[$1]:-}" ]] && return 0; DONE[$1]=1
  local json ver url name sha dep
  json=$(curl -fsSL -A "$UA" -G "https://api.modrinth.com/v2/project/$1/version" \
    --data-urlencode "game_versions=[\"$MC\"]" --data-urlencode 'loaders=["neoforge"]') || { MISSING+=("$1"); return 0; }
  ver=$(jq -c 'sort_by(.date_published) | reverse | (map(select(.version_type=="release"))[0] // .[0])' <<<"$json")
  [[ "$ver" == null ]] && { MISSING+=("$1"); return 0; }
  url=$(jq -r '(.files|map(select(.primary))[0] // .files[0]).url' <<<"$ver")
  name=$(jq -r '(.files|map(select(.primary))[0] // .files[0]).filename' <<<"$ver")
  sha=$(jq -r '(.files|map(select(.primary))[0] // .files[0]).hashes.sha512' <<<"$ver")
  curl -fsSL -A "$UA" -o "mods/$name" "$url"
  echo "$sha  mods/$name" | sha512sum -c --quiet
  echo "OK  $name"
  for dep in $(jq -r '.dependencies[] | select(.dependency_type=="required") | .project_id // empty' <<<"$ver"); do
    get_mod "$dep"
  done
}

find mods -name '*.jar' ! -name 'snowsmp*' -delete  # nasze mody zostaja
for m in simple-voice-chat create farmers-delight supplementaries snowy-spirit \
         waystones sophisticated-backpacks lithium ferrite-core chunky; do
  get_mod "$m"
done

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
