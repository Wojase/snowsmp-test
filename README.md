# SnowSMP (Minecraft 1.21.1, NeoForge)

## Build
Po pushu GitHub Actions buduje `snowsmp-mod` (jar) i `snowsmp-paczka` (SnowSMP.mrpack).

## Serwer (LXC Ubuntu 24.04, 8 vCPU, 12 GB RAM)
1. `bash install.sh`
2. Skopiuj jar moda do `/opt/snowsmp/mods/`
3. `cd /opt/snowsmp && tmux new -s snow ./run.sh nogui`

## playit.gg
- tunel Minecraft Java -> 25565
- tunel Simple Voice Chat -> 24454, adres wpisz jako `voice_host` w `config/voicechat/voicechat-server.properties`

## Komendy (konsola / OP)
- `whitelist add NICK`
- `worldborder set 1000`
- `snowpvp on|off|auto`

## Backup
Zatrzymaj serwer (`stop`), potem `tar czf backup-$(date +%F).tar.gz -C /opt/snowsmp world`

## Gracze
Zaimportuj SnowSMP.mrpack (Dawn, Modrinth App, Prism). Potrzebny kupiony Minecraft Java.
