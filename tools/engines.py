"""Test silnikow: neoforge | youer | arclight. Serwer z modami SnowSMP, swiatem alpy, WorldEdit i TAB.
Wynik: wyniki/RAPORT.md + logi."""
import glob, json, os, re, shutil, socket, struct, subprocess, sys, time, urllib.parse, urllib.request, zipfile

ENGINE = sys.argv[1]
MC = "1.21.1"
DIR = "srv"
OUT = "wyniki"
PASSWORD = "ci-only"
TOKEN = os.environ.get("GH_TOKEN", "")
CLIENT_ONLY = ("sodium", "iris", "xaero")
report = [f"# Silnik: {ENGINE}", ""]


def get(url, gh=False):
    headers = {"User-Agent": "SnowSMP-ci/0.2"}
    if gh and TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
        return r.read()


def save(url, path, gh=False):
    open(path, "wb").write(get(url, gh))


def modrinth(project, loaders):
    q = urllib.parse.urlencode({"game_versions": json.dumps([MC]), "loaders": json.dumps(loaders)})
    vs = json.loads(get(f"https://api.modrinth.com/v2/project/{project}/version?{q}"))
    if not vs:
        return None
    vs.sort(key=lambda v: v["date_published"], reverse=True)
    v = next((v for v in vs if v["version_type"] == "release"), vs[0])
    f = next((f for f in v["files"] if f["primary"]), v["files"][0])
    return f["url"], f["filename"]


def add(project, loaders, folder, label):
    try:
        hit = modrinth(project, loaders)
    except Exception as e:
        hit = None
        print("modrinth blad", project, e)
    if not hit:
        report.append(f"- {label}: BRAK wersji {MC} dla {loaders}")
        return False
    os.makedirs(f"{DIR}/{folder}", exist_ok=True)
    save(hit[0], f"{DIR}/{folder}/{hit[1]}")
    report.append(f"- {label}: {hit[1]} -> {folder}/")
    return True


def gh_asset(repo, pattern, pages=5):
    rx = re.compile(pattern)
    for page in range(1, pages + 1):
        rel = json.loads(get(f"https://api.github.com/repos/{repo}/releases?per_page=100&page={page}", gh=True))
        if not rel:
            break
        for r in rel:
            for a in r["assets"]:
                if rx.search(a["name"]):
                    return a["browser_download_url"], a["name"]
    return None


def neoforge_version():
    meta = get("https://maven.neoforged.net/releases/net/neoforged/neoforge/maven-metadata.xml").decode()
    return max(re.findall(r"<version>(21\.1\.\d+)</version>", meta), key=lambda s: int(s.split(".")[2]))


def install_engine():
    os.makedirs(DIR, exist_ok=True)
    if ENGINE == "neoforge":
        nf = neoforge_version()
        save(f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{nf}/neoforge-{nf}-installer.jar", "nf.jar")
        subprocess.run(["java", "-jar", os.path.abspath("nf.jar"), "--installServer"], cwd=DIR, check=True,
                       stdout=subprocess.DEVNULL)
        report.append(f"- silnik: NeoForge {nf}")
        return ["bash", "run.sh", "nogui"]
    if ENGINE == "arclight":
        hit = gh_asset("IzzelAliz/Arclight", r"arclight-neoforge-1\.21\.1-.*\.jar$")
    else:
        hit = gh_asset("MohistMC/Youer", r"(?i)youer.*1\.21\.1.*\.jar$")
        if not hit:
            for url in ("https://api.mohistmc.com/project/youer/1.21.1/builds/latest/download",
                        "https://api.mohistmc.com/api/v2/projects/youer/1.21.1/builds/latest/download",
                        "https://mohistmc.com/api/v2/projects/youer/1.21.1/builds/latest/download"):
                try:
                    save(url, f"{DIR}/server.jar")
                    if zipfile.is_zipfile(f"{DIR}/server.jar"):
                        hit = (url, "server.jar")
                        break
                except Exception as e:
                    print("youer url", url, e)
    if not hit:
        report.append("- silnik: NIE ZNALEZIONO pliku do pobrania")
        finish(False)
    if hit[1] != "server.jar":
        save(hit[0], f"{DIR}/server.jar", gh=False)
    report.append(f"- silnik: {hit[1]}")
    return ["java", "-Xmx6G", "-jar", "server.jar", "nogui"]


def rcon(cmd):
    def recv(s, n):
        d = b""
        while len(d) < n:
            c = s.recv(n - len(d))
            if not c:
                raise ConnectionError
            d += c
        return d

    def pkt(s, kind, body):
        p = struct.pack("<ii", 1, kind) + body.encode() + b"\0\0"
        s.sendall(struct.pack("<i", len(p)) + p)
        return recv(s, struct.unpack("<i", recv(s, 4))[0])[8:-2].decode(errors="replace")
    with socket.create_connection(("127.0.0.1", 25575), timeout=30) as s:
        pkt(s, 3, PASSWORD)
        return pkt(s, 2, cmd)


def finish(ok):
    report.insert(1, f"**Wynik: {'DZIALA' if ok else 'NIE DZIALA'}**")
    os.makedirs(OUT, exist_ok=True)
    open(f"{OUT}/RAPORT.md", "w").write("\n".join(report) + "\n")
    for f in ["log.txt"] + glob.glob(f"{DIR}/logs/latest.log") + glob.glob(f"{DIR}/crash-reports/*.txt"):
        if os.path.exists(f):
            shutil.copy(f, OUT)
    print("\n".join(report))
    sys.exit(0)


def main():
    cmd = install_engine()
    # mody z paczki SnowSMP (bez klienckich) + nasz mod
    index = json.loads(zipfile.ZipFile("SnowSMP.mrpack").read("modrinth.index.json"))
    os.makedirs(f"{DIR}/mods", exist_ok=True)
    for f in index["files"]:
        name = f["path"].split("/")[-1]
        if not name.lower().startswith(CLIENT_ONLY):
            save(f["downloads"][0].replace(" ", "%20"), f"{DIR}/mods/{name}")
    for jar in glob.glob("build/libs/*.jar"):
        shutil.copy(jar, f"{DIR}/mods/")
    report.append(f"- mody: {len(os.listdir(DIR + '/mods'))} plikow")
    if ENGINE == "neoforge":
        add("worldedit", ["neoforge"], "mods", "WorldEdit (mod)")
        add("3o3inmWM", ["neoforge"], "mods", "Tab lista (mod)")
    else:
        add("worldedit", ["paper", "bukkit", "spigot"], "plugins", "WorldEdit (plugin)")
        add("tab-was-taken", ["paper", "bukkit", "spigot"], "plugins", "TAB (plugin)")
    subprocess.run([sys.executable, "tools/genworld.py", "alpy", f"{DIR}/world"], check=True)
    open(f"{DIR}/eula.txt", "w").write("eula=true\n")
    open(f"{DIR}/server.properties", "w").write(
        f"online-mode=false\nenable-rcon=true\nrcon.password={PASSWORD}\nrcon.port=25575\n"
        "level-type=minecraft\\:flat\ngenerate-structures=false\nview-distance=8\n")
    open(f"{DIR}/user_jvm_args.txt", "w").write("-Xmx6G\n")
    start = time.time()
    proc = subprocess.Popen(cmd, cwd=DIR, stdout=open("log.txt", "w"), stderr=subprocess.STDOUT, stdin=subprocess.PIPE)
    ok = False
    while time.time() - start < 1200 and proc.poll() is None:
        try:
            rcon("list"); ok = True; break
        except OSError:
            time.sleep(5)
    report.append(f"- start: {'OK po %d s' % (time.time() - start) if ok else 'NIE WSTAL'}")
    if ok:
        time.sleep(20)
        for c in ("list", "plugins", "version", "worldedit version", "tab", "worldborder get", "snowpvp auto", "tps", "neoforge tps"):
            try:
                out = rcon(c).strip().replace("\n", " ")
            except OSError as e:
                out = f"(blad {e})"
            report.append(f"- `{c}` -> {re.sub(r'§.', '', out)[:300] or '(pusto)'}")
        try:
            rcon("stop")
        except OSError:
            pass
        try:
            proc.wait(120)
        except subprocess.TimeoutExpired:
            proc.kill()
    else:
        proc.kill()
    log = open("log.txt", errors="replace").read()
    errors = [l for l in log.splitlines() if re.search(r"/ERROR\]|FATAL|Exception", l)]
    report.append(f"- linii z bledami w logu: {len(errors)}")
    report.extend(["", "```"] + [e[:220] for e in errors[:40]] + ["```"])
    finish(ok)


main()
