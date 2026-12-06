"""Instaluje mody z SnowSMP.mrpack. Uzycie: python3 tools/install_mods.py SnowSMP.mrpack KATALOG_MODS server|client"""
import hashlib, json, os, sys, urllib.request, zipfile

pack, target, side = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(target, exist_ok=True)
index = json.loads(zipfile.ZipFile(pack).read("modrinth.index.json"))
wanted = set()
for f in index["files"]:
    if f.get("env", {}).get(side) == "unsupported":
        continue
    name = f["path"].split("/")[-1]
    wanted.add(name)
    out = os.path.join(target, name)
    if os.path.exists(out) and hashlib.sha512(open(out, "rb").read()).hexdigest() == f["hashes"]["sha512"]:
        continue
    req = urllib.request.Request(f["downloads"][0].replace(" ", "%20"), headers={"User-Agent": "SnowSMP-install/0.2"})
    data = urllib.request.urlopen(req, timeout=120).read()
    if hashlib.sha512(data).hexdigest() != f["hashes"]["sha512"]:
        sys.exit("Zla suma kontrolna: " + name)
    open(out, "wb").write(data)
    print("OK ", name)
for old in os.listdir(target):
    if old.endswith(".jar") and old not in wanted and not old.startswith("snowsmp"):
        os.remove(os.path.join(target, old))
        print("usunieto stary:", old)
print(f"Gotowe: {len(wanted)} modow ({side})")