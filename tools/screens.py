"""Test w CI: serwer + klient SnowBot na wirtualnym ekranie, screeny do folderu screens/."""
import os, shutil, socket, struct, subprocess, sys, time, zipfile, json, urllib.request

CLIENT_ONLY = ("sodium", "iris", "xaero")
VARIANT = os.environ.get("WARIANT", "alpy")
FLAT = ('{"biome"\\:"minecraft\\:frozen_ocean","layers"\\:[{"block"\\:"minecraft\\:bedrock","height"\\:1},'
        '{"block"\\:"minecraft\\:stone","height"\\:104},{"block"\\:"minecraft\\:water","height"\\:22}]}')
PASSWORD = "ci-only"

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
        "onboardAccessibility:false\nskipMultiplayerWarning:true\nrenderDistance:16\nchatVisibility:2\nfov:0.0\n"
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
        for c in ("time set noon", "weather clear", "gamerule doDaylightCycle false", "gamemode spectator SnowBot"):
            rcon(c)
        shots = {
            "01_wioska_z_lotu": "0 130 90 180 35", "02_choinka": "14 76 20 145 -8", "03_ulica": "-62 73 0 -90 3",
            "04_domki": "-40 76 4 180 10", "05_dom_mikolaja": "0 76 -34 180 3", "06_wioska_noc": "30 90 42 143 25",
            "07_jarmark": "0 86 226 180 30", "08_arena": "-170 108 248 180 38", "09_arena_srodek": "-170 73 218 180 5",
            "10_stacja": "20 78 232 51 14", "11_tory": "258 92 130 -20 20", "12_fabryka": "200 98 -120 180 25",
            "13_gora": "0 115 -90 180 -8", "14_jezioro": "90 95 70 -90 22", "15_panorama": "150 150 150 135 32",
        }
        subprocess.run("xdotool search --name Minecraft windowfocus --sync key F1", shell=True)
        time.sleep(30)
        for name, where in shots.items():
            rcon("time set " + ("midnight" if name.endswith("noc") else "noon"))
            rcon("tp SnowBot " + where)
            time.sleep(25)
            subprocess.run(["import", "-window", "root", "-trim", f"screens/{name}.png"], check=True)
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
