"""Buduje SnowSMP.mrpack z modow na Modrinth. Kazdy plik ma pole env (klient/serwer)."""
import json, re, sys, urllib.parse, urllib.request, zipfile

MC = "1.21.1"
MODS = [
    # podstawa
    "simple-voice-chat", "geckolib", "create", "farmers-delight", "supplementaries", "snowy-spirit", "waystones",
    "sophisticated-backpacks", "lithium", "ferrite-core", "chunky", "sodium", "iris", "xaeros-minimap",
    # jedzenie i swieta
    "handson-delight", "festive-delight", "brewin-and-chewin", "snow-real-magic",
    # meble i budowanie
    "handcrafted", "macaws-furniture", "macaws-roofs", "macaws-windows", "macaws-lights-and-lamps", "macaws-bridges",
    # Create i metro
    "create-steam-n-rails-1.21.1", "create-railways-navigator", "dragonlib", "create-deco", "copycats", "create-bits-n-bobs",
    # zabawa, klimat, wygoda
    "emotecraft", "sound-physics-remastered", "ambientsounds", "handson-vanilla", "jade", "emi", "appleskin",
    "xaeros-world-map", "dynamic-lights",
]
CLIENT_ONLY = ("sodium", "iris", "xaero")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "SnowSMP-pack/0.2"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


done, files, missing = set(), {}, []


def add(project):
    if project in done:
        return
    done.add(project)
    q = urllib.parse.urlencode({"game_versions": json.dumps([MC]), "loaders": json.dumps(["neoforge"])})
    versions = json.loads(get(f"https://api.modrinth.com/v2/project/{project}/version?{q}"))
    if not versions:
        missing.append(project)
        return
    info = json.loads(get(f"https://api.modrinth.com/v2/project/{project}"))
    versions.sort(key=lambda v: v["date_published"], reverse=True)
    v = next((v for v in versions if v["version_type"] == "release"), versions[0])
    f = next((f for f in v["files"] if f["primary"]), v["files"][0])
    server = info.get("server_side", "required")
    if f["filename"].lower().startswith(CLIENT_ONLY):
        server = "unsupported"
    files[f["filename"]] = {"path": "mods/" + f["filename"], "hashes": f["hashes"],
                            "env": {"client": "required" if info.get("client_side") != "unsupported" else "unsupported",
                                    "server": "unsupported" if server == "unsupported" else "required"},
                            "downloads": [f["url"]], "fileSize": f["size"]}
    for d in v["dependencies"]:
        if d["dependency_type"] == "required" and d["project_id"]:
            add(d["project_id"])


for m in MODS:
    add(m)
top = [m for m in missing if m in MODS]
if top:
    sys.exit("Brak wersji " + MC + " NeoForge: " + ", ".join(top))
if missing:
    print("Pominiete zaleznosci (nie na NeoForge):", ", ".join(missing))
meta = get("https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml").decode()
nf = max(re.findall(r"<version>(21\.1\.\d+)</version>", meta), key=lambda s: int(s.split(".")[2]))
index = {"formatVersion": 1, "game": "minecraft", "versionId": "0.2.0", "name": "SnowSMP",
         "files": list(files.values()), "dependencies": {"minecraft": MC, "neoforge": nf}}
with zipfile.ZipFile("SnowSMP.mrpack", "w") as z:
    z.writestr("modrinth.index.json", json.dumps(index, indent=2))
    for jar in sys.argv[1:]:
        z.write(jar, "overrides/mods/" + jar.split("/")[-1])
srv = sum(1 for f in files.values() if f["env"]["server"] != "unsupported")
print(f"SnowSMP.mrpack: {len(files)} modow (na serwer: {srv}), NeoForge {nf}")