"""Lokalne screeny na Windows (GPU). Uzycie:
python tools/local_shots.py [--wariant alpy] [--tylko 4x,4y] [--bez-swiata]
Screeny trafiaja do screens-local/."""
import argparse, ctypes, glob, json, math, os, shutil, socket, struct, subprocess, sys, time

sys.path.insert(0, os.path.dirname(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
GRADLE = os.environ.get("SNOW_GRADLE") or shutil.which("gradle") or "gradle"
JAVA21 = os.environ.get("SNOW_JAVA", r"C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot")
PASSWORD = "local-only"
OUT = "screens-local"

ap = argparse.ArgumentParser()
ap.add_argument("--wariant", default="alpy")
ap.add_argument("--tylko", default="")
ap.add_argument("--bez-swiata", action="store_true")
ap.add_argument("--czekaj", type=int, default=12)
ap.add_argument("--kadr", action="append", default=[], help="nazwa:x,y,z:tx,ty,tz[:pora]")
ap.add_argument("--cmd", action="append", default=[], help="komenda serwera przed zdjeciami")
ap.add_argument("--mody", action="store_true", help="pobierz mody od nowa")
args = ap.parse_args()


def rcon(command):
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
        return pkt(s, 2, command)


def look(cam, target):
    dx, dy, dz = (t - c for t, c in zip(target, cam))
    yaw = -math.degrees(math.atan2(dx, dz))
    pitch = -math.degrees(math.atan2(dy, math.hypot(dx, dz)))
    return f"{cam[0]} {cam[1]} {cam[2]} {yaw:.1f} {pitch:.1f}"


user32 = ctypes.windll.user32


def mc_window():
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _):
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        if buf.value.startswith("Minecraft") and user32.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    user32.EnumWindows(cb, 0)
    return found[0] if found else None


def key(vk):
    hwnd = mc_window()
    if hwnd:
        user32.ShowWindow(hwnd, 9)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.4)
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.08)
    user32.keybd_event(vk, 0, 2, 0)


def wait(check, what, proc, limit=900):
    end = time.time() + limit
    while time.time() < end:
        if proc.poll() is not None:
            sys.exit(f"{what}: proces sie zakonczyl")
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(3)
    sys.exit(f"{what}: za dlugo")


def mods():
    import urllib.request, zipfile
    if glob.glob("run-server/mods/*.jar") and not args.mody:
        return
    for d in ("run-server/mods", "run-client/mods"):
        for j in glob.glob(d + "/*.jar"):
            os.remove(j)
    subprocess.run([sys.executable, "tools/mrpack.py"], check=True)
    index = json.loads(zipfile.ZipFile("SnowSMP.mrpack").read("modrinth.index.json"))
    for f in index["files"]:
        name = f["path"].split("/")[-1]
        if f.get("env", {}).get("server") == "unsupported":
            continue
        urllib.request.urlretrieve(f["downloads"][0].replace(" ", "%20"), "run-server/mods/" + name)
        shutil.copy("run-server/mods/" + name, "run-client/mods/" + name)
        print("mod:", name, flush=True)


def prepare():
    for d in ("run-server/mods", "run-client/mods", OUT):
        os.makedirs(d, exist_ok=True)
    mods()
    if not args.bez_swiata or not os.path.exists("run-server/world"):
        shutil.rmtree("run-server/world", ignore_errors=True)
        subprocess.run([sys.executable, "tools/genworld.py", args.wariant, "run-server/world"], check=True)
    open("run-server/eula.txt", "w").write("eula=true\n")
    flat = ('{"biome"\\:"minecraft\\:frozen_ocean","layers"\\:[{"block"\\:"minecraft\\:bedrock","height"\\:1},'
            '{"block"\\:"minecraft\\:stone","height"\\:104},{"block"\\:"minecraft\\:water","height"\\:22}]}')
    open("run-server/server.properties", "w").write(
        "online-mode=false\nserver-ip=127.0.0.1\nenable-rcon=true\n"
        f"rcon.password={PASSWORD}\nrcon.port=25575\nview-distance=16\nspawn-protection=0\n"
        f"level-type=minecraft\\:flat\ngenerator-settings={flat}\ngenerate-structures=false\n")
    opts = "run-client/options.txt"
    if not os.path.exists(opts):
        open(opts, "w").write("onboardAccessibility:false\nskipMultiplayerWarning:true\nrenderDistance:16\n"
                              "pauseOnLostFocus:false\ntutorialStep:none\nchatVisibility:2\nfov:0.15\n"
                              "graphicsMode:1\nrenderClouds:\"false\"\nguiScale:2\n")


def main():
    prepare()
    poi = json.load(open("run-server/world/poi.json"))
    import screens_list
    shots = list(screens_list.SHOTS) + [tuple(u) for u in poi.get("ujecia", [])]
    for k in args.kadr:
        parts = k.split(":")
        cam = [float(c) for c in parts[1].split(",")]
        tgt = [float(c) for c in parts[2].split(",")]
        shots.append((parts[0], cam, tgt, parts[3] if len(parts) > 3 else "dzien"))
    if args.tylko:
        args.tylko += "," + ",".join(k.split(":")[0] for k in args.kadr) if args.kadr else ""
    if args.tylko:
        shots = [s for s in shots if any(s[0].startswith(p) for p in args.tylko.split(","))]
    env = dict(os.environ, JAVA_HOME=JAVA21)
    server = subprocess.Popen([GRADLE, "runServer", "--no-daemon", "-q"], env=env,
                              stdout=open(OUT + "/server.log", "w"), stderr=subprocess.STDOUT)
    client = None
    try:
        wait(lambda: rcon("list") is not None, "serwer", server)
        client = subprocess.Popen([GRADLE, "runClient", "--no-daemon", "-q"], env=env,
                                  stdout=open(OUT + "/client.log", "w"), stderr=subprocess.STDOUT)
        wait(lambda: "SnowBot" in rcon("list"), "klient", client)
        for c in ("gamerule doDaylightCycle false", "gamerule doWeatherCycle false", "gamemode spectator SnowBot"):
            rcon(c)
        for c in args.cmd:
            print("cmd:", c, "->", rcon(c).strip()[:120], flush=True)
        time.sleep(8)
        key(0x70)                                         # F1: bez HUD
        shotdir = "run-client/screenshots"
        os.makedirs(shotdir, exist_ok=True)
        for name, cam, target, when in sorted(shots):
            rcon("time set " + {"dzien": "1500", "zachod": "12600", "noc": "18000", "snieg": "3000"}[when])
            rcon("weather " + ("rain" if when == "snieg" else "clear"))
            rcon("tp SnowBot " + look(cam, target))
            time.sleep(args.czekaj)
            before = set(glob.glob(shotdir + "/*.png"))
            key(0x71)                                     # F2: screenshot
            for _ in range(30):
                new = set(glob.glob(shotdir + "/*.png")) - before
                if new:
                    time.sleep(0.5)
                    shutil.move(new.pop(), f"{OUT}/{name}.png")
                    print("screen:", name, flush=True)
                    break
                time.sleep(0.3)
            else:
                print("BRAK screena:", name, flush=True)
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
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)


main()
