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

## Swiat (wyspa)
`python3 tools/genworld.py alpy|fiordy|dolina world`

```
1. Zatrzymaj serwer. Jesli jest stary folder "world", zmien mu nazwe.
2. Utworz pusty folder "world" w katalogu serwera i rozpakuj do niego zip (maja byc world/region i world/datapacks).
3. Do server.properties dopisz (usun wczesniejsze linie o tych samych nazwach):
level-type=minecraft\:flat
generator-settings={"biome"\:"minecraft\:frozen_ocean","layers"\:[{"block"\:"minecraft\:bedrock","height"\:1},{"block"\:"minecraft\:stone","height"\:104},{"block"\:"minecraft\:water","height"\:22}]}
generate-structures=false
4. Uruchom serwer. Sprawdz border komenda: worldborder get (ma byc 1000).
```
