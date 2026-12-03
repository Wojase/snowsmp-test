"""Test w CI: serwer + klient SnowBot na wirtualnym ekranie, screeny do folderu screens/."""
import math, os, shutil, socket, struct, subprocess, sys, time, zipfile, json, urllib.request

CLIENT_ONLY = ("sodium", "iris", "xaero")
VARIANT = os.environ.get("WARIANT", "alpy")
FLAT = ('{"biome"\\:"minecraft\\:frozen_ocean","layers"\\:[{"block"\\:"minecraft\\:bedrock","height"\\:1},'
        '{"block"\\:"minecraft\\:stone","height"\\:104},{"block"\\:"minecraft\\:water","height"\\:22}]}')
PASSWORD = "ci-only"

def look(cam, target):
    dx, dy, dz = (t - c for t, c in zip(target, cam))
    yaw = -math.degrees(math.atan2(dx, dz))
    pitch = -math.degrees(math.atan2(dy, math.hypot(dx, dz)))
    return f"{cam[0]} {cam[1]} {cam[2]} {yaw:.1f} {pitch:.1f}"


SHOTS = [
    ("01_wioska_z_lotu", (62, 112, 82), (0, 72, -5), "dzien"),
    ("02_choinka", (15, 73, 17), (0, 88, 0), "dzien"),
    ("03_ulica_do_mikolaja", (0, 75, -16), (0, 80, -78), "dzien"),
    ("04_domy_z_bliska", (-2, 74, -36), (-16, 75, -45), "dzien"),
    ("05_dom_mikolaja", (14, 80, -52), (0, 84, -78), "dzien"),
    ("06_karczma", (31, 74, 4), (28, 76, -16), "dzien"),
    ("07_wioska_noc", (-55, 100, 70), (0, 72, 0), "noc"),
    ("08_ulica_noc", (2, 74, 70), (0, 76, 20), "noc"),
    ("09_wioska_snieg", (-8, 79, 38), (0, 80, 0), "snieg"),
    ("10_jarmark", (32, 92, 222), (0, 70, 190), "dzien"),
    ("11_jarmark_noc", (14, 73, 176), (-5, 74, 198), "noc"),
    ("12_arena", (-118, 92, 252), (-170, 72, 200), "dzien"),
    ("13_arena_srodek", (-170, 73, 214), (-170, 78, 176), "dzien"),
    ("14_stacja", (14, 77, 236), (-4, 73, 246), "dzien"),
    ("16_fabryka", (232, 92, -130), (200, 78, -168), "dzien"),
    ("17_gora", (60, 105, -160), (0, 150, -300), "dzien"),
    ("18_jezioro_lodowisko", (92, 80, 40), (130, 64, 64), "zachod"),
    ("19_panorama_zachod", (190, 160, 190), (0, 72, 0), "zachod"),
    ("20_panorama_noc", (-180, 150, -150), (0, 72, 0), "noc"),
]


def prepare():
    for d in ("run-server/mods", "run-client/mods", "screens"):
        os.makedirs(d, exist_ok=True)
    subprocess.run([sys.executable, "tools/mrpack.py"], check=True)
    subprocess.run([sys.executable, "tools/genworld.py", VARIANT, "run-server/world"], check=True)
    shutil.copy("run-server/world/podglad.png", "screens/mapa.png")
    index = json.loads(zipfile.ZipFile("SnowSMP.mrpack").read("modrinth.index.json"))
    for f in index["files"]:
        name = f["path"].split("/")[-1]
        if name.lower().startswith(CLIENT_ONLY):
            continue
        urllib.request.urlretrieve(f["downloads"][0].replace(" ", "%20"), "run-server/mods/" + name)
        shutil.copy("run-server/mods/" + name, "run-client/mods/" + name)
    open("run-server/eula.txt", "w").write("eula=true\n")
    open("run-server/server.properties", "w").write(
        "online-mode=false\nserver-ip=127.0.0.1\nenable-rcon=true\n"
        f"rcon.password={PASSWORD}\nrcon.port=25575\nview-distance=16\nspawn-protection=0\n"
        f"level-type=minecraft\\:flat\ngenerator-settings={FLAT}\ngenerate-structures=false\n")
    open("run-client/options.txt", "w").write(
        "onboardAccessibility:false\nskipMultiplayerWarning:true\nrenderDistance:16\nchatVisibility:2\nfov:0.15\ngraphicsMode:1\nrenderClouds:\"false\"\nentityShadows:true\n"
        "pauseOnLostFocus:false\ntutorialStep:none\n")

def recv(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("rcon zamkniety")
        data += chunk
    return data

def packet(sock, kind, body):
    payload = struct.pack("<ii", 1, kind) + body.encode() + b"\0\0"
    sock.sendall(struct.pack("<i", len(payload)) + payload)
    size = struct.unpack("<i", recv(sock, 4))[0]
    return recv(sock, size)[8:-2].decode(errors="replace")

def rcon(command):
    with socket.create_connection(("127.0.0.1", 25575), timeout=30) as s:
        packet(s, 3, PASSWORD)
        return packet(s, 2, command)

def wait(check, what, proc, limit=900):
    end = time.time() + limit
    while time.time() < end:
        if proc.poll() is not None:
            sys.exit(f"{what}: proces sie zakonczyl, zobacz logi")
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(5)
    sys.exit(f"{what}: za dlugo, zobacz logi")

def main():
    prepare()
    server = subprocess.Popen(["gradle", "runServer", "--no-daemon"],
                              stdout=open("screens/server.log", "w"), stderr=subprocess.STDOUT)
    client = None
    try:
        wait(lambda: rcon("list") is not None, "serwer", server)
        client = subprocess.Popen(["gradle", "runClient", "--no-daemon"],
                                  stdout=open("screens/client.log", "w"), stderr=subprocess.STDOUT)
        wait(lambda: "SnowBot" in rcon("list"), "klient", client)
        time.sleep(60)
        for c in ("weather clear", "gamerule doDaylightCycle false", "gamerule doWeatherCycle false",
                  "gamemode spectator SnowBot"):
            rcon(c)
        subprocess.run("xdotool search --name Minecraft windowfocus --sync key F1", shell=True)
        win = subprocess.run("xdotool search --onlyvisible --name Minecraft | head -1", shell=True,
                             capture_output=True, text=True).stdout.strip()
        poi = json.load(open("run-server/world/poi.json"))
        hgt = lambda x, z: poi["wysokosc"].get(f"{round(x / 4) * 4},{round(z / 4) * 4}", 70)
        shots = list(SHOTS)
        for x, z, ax, az, entering in poi.get("portale", [])[:1]:
            out = -1 if entering else 1          # strona poza tunelem
            dx, dz = (az, ax) if ax == 0 else (az, ax)
            along = (1, 0) if ax == 0 else (0, 1)
            cx, cz = x + along[0] * out * 22 + 6, z + along[1] * out * 22 + 6
            cy = max(hgt(cx, cz), 72) + 10
            shots.append(("15_tunel", (cx, cy, cz), (x, 75, z), "dzien"))
        for name, cam, target, when in sorted(shots):
            rcon("time set " + {"dzien": "1500", "zachod": "12600", "noc": "18000", "snieg": "3000"}[when])
            rcon("weather " + ("rain" if when == "snieg" else "clear"))
            rcon("tp SnowBot " + look(cam, target))
            time.sleep(28)
            subprocess.run(["import", "-window", win or "root", f"screens/{name}.png"], check=True)
            print("screen:", name)
    finally:
        try:
            rcon("stop")
        except OSError:
            pass
        for p in (client, server):
            if p:
                try:
                    p.wait(timeout=60 if p is server else 5)
                except subprocess.TimeoutExpired:
                    p.kill()

main()
