"""Buduje SnowSMP.mrpack z modow na Modrinth."""
import json, re, sys, urllib.parse, urllib.request, zipfile

MC = "1.21.1"
MODS = ["simple-voice-chat", "create", "farmers-delight", "supplementaries", "snowy-spirit", "waystones",
        "sophisticated-backpacks", "lithium", "ferrite-core", "sodium", "iris", "xaeros-minimap"]

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "SnowSMP-pack/0.1"})
    with urllib.request.urlopen(req) as r:
        return r.read()

done, files = set(), {}

def add(project):
    if project in done:
        return
    done.add(project)
    q = urllib.parse.urlencode({"game_versions": json.dumps([MC]), "loaders": json.dumps(["neoforge"])})
    versions = json.loads(get(f"https://api.modrinth.com/v2/project/{project}/version?{q}"))
    if not versions:
        sys.exit(f"Brak wersji {MC} NeoForge: {project}")
    versions.sort(key=lambda v: v["date_published"], reverse=True)
    v = next((v for v in versions if v["version_type"] == "release"), versions[0])
    f = next((f for f in v["files"] if f["primary"]), v["files"][0])
    files[f["filename"]] = {"path": "mods/" + f["filename"], "hashes": f["hashes"],
                            "downloads": [f["url"]], "fileSize": f["size"]}
    for d in v["dependencies"]:
        if d["dependency_type"] == "required" and d["project_id"]:
            add(d["project_id"])

for m in MODS:
    add(m)
meta = get("https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml").decode()
nf = max(re.findall(r"<version>(21\.1\.\d+)</version>", meta), key=lambda s: int(s.split(".")[2]))
index = {"formatVersion": 1, "game": "minecraft", "versionId": "0.1.0", "name": "SnowSMP",
         "files": list(files.values()), "dependencies": {"minecraft": MC, "neoforge": nf}}
with zipfile.ZipFile("SnowSMP.mrpack", "w") as z:
    z.writestr("modrinth.index.json", json.dumps(index, indent=2))
    for jar in sys.argv[1:]:
        z.write(jar, "overrides/mods/" + jar.split("/")[-1])
print(f"SnowSMP.mrpack: {len(files)} modow, NeoForge {nf}")
