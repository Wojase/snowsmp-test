"""Bronie z bossow: z opisu prostopadloscianow robi model 3D (Java item model), teksture 32x32 z probek
kolorow oraz ikonke 16x16 do ekwipunku (rzut tego samego modelu pod katem 45 stopni).

python tools/weapons.py   -> src/main/resources/assets/snowsmp/{models,textures}/item/
W reku i w ramce widac model 3D, w ekwipunku ikonke (neoforge:separate_transforms)."""
import json, math, os, random
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "src", "main", "resources", "assets", "snowsmp")

# nazwa -> kolor bazowy, zmiennosc, wzor
SW = {
    "coal": ("#2b2b30", 10, None), "wrap_blue": ("#2f4f8f", 14, "wrap"), "carrot": ("#e2802a", 14, None),
    "snow": ("#f4f8fc", 6, None), "ice": ("#cdeeff", 10, None), "ice_core": ("#8ed2fb", 12, None),
    "wood": ("#6b4a2b", 14, "grain"), "fur": ("#e6e1d6", 12, None), "packed_ice": ("#8db6e6", 14, "crack"),
    "iron": ("#9ea3a8", 10, None), "leather": ("#3b2416", 10, "wrap"), "ribbon": ("#b51420", 10, None),
    "twig": ("#4a3020", 14, "grain"), "chain": ("#55575c", 10, None), "ember": ("#ff7a1c", 30, None),
    "staff": ("#3d2a4d", 12, "grain"), "silver": ("#c9ced8", 8, None), "crystal": ("#8fe6ff", 18, "crack"),
    "cane": ("#d8202a", 0, "stripes"), "gum": ("#2fa84f", 10, None), "icing": ("#fbf6ec", 5, None),
    "ginger": ("#b0672b", 14, "dots"), "tentacle": ("#7a3c8a", 12, "dots"), "pearl": ("#43d3c3", 12, None),
    "dprism": ("#2e5e5a", 12, None), "bone": ("#ebe5d0", 8, None), "teal": ("#3aa7a0", 12, None),
    "black": ("#1c1c1f", 6, "wrap"), "gold": ("#e8b923", 14, None), "ruby": ("#c0182a", 12, None),
    "blade": ("#dadfe5", 8, None), "navy": ("#1f4fbf", 12, None), "red_coat": ("#c21f2a", 10, None),
}
NAMES = list(SW)
assert len(NAMES) <= 64


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def texture():
    rnd = random.Random(7)
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    for i, name in enumerate(NAMES):
        base, var, pat = SW[name]
        r0, g0, b0 = hexrgb(base)
        ox, oy = (i % 8) * 4, (i // 8) * 4
        for y in range(4):
            for x in range(4):
                d = rnd.randint(-var, var)
                if pat == "wrap" and (x + y) % 3 == 0:
                    d -= 22
                if pat == "grain" and x % 2 == 0:
                    d -= 10
                if pat == "crack" and (x == y or x + y == 3) and rnd.random() < 0.6:
                    d += 26
                if pat == "dots" and (x, y) in ((1, 1), (3, 2), (0, 3)):
                    d += 30
                c = (r0 + d, g0 + d, b0 + d)
                if pat == "stripes":
                    c = (216, 32, 42) if (x + y) % 4 < 2 else (246, 240, 236)
                img.putpixel((ox + x, oy + y), tuple(max(0, min(255, v)) for v in c) + (255,))
    return img


def uv(name):
    i = NAMES.index(name)
    u, v = (i % 8) * 2, (i // 8) * 2
    return [u + 0.25, v + 0.25, u + 1.75, v + 1.75]


def box(f, t, sw, rot=None):
    return {"from": f, "to": t, "sw": sw, "rot": rot}


# ------------------------------------------------------------------ bronie (pion: rekojesc w dole, ostrze w gorze)
WEAPONS = {
    "sniezna_szabla": dict(
        name="Śnieżna Szabla", boss="Zbuntowany Bałwan",
        lore=["Trafienie spowalnia wroga.", "Wykuta z wiecznego lodu."],
        boxes=[box([7, -2, 7], [9, 0, 9], "coal"), box([7.25, 0, 7.25], [8.75, 7, 8.75], "wrap_blue"),
               box([4, 7, 7], [12, 8.5, 9], "carrot"), box([2.5, 6.5, 6.5], [4.5, 9, 9.5], "snow"),
               box([11.5, 6.5, 6.5], [13.5, 9, 9.5], "snow"), box([6.5, 8.5, 7.5], [9.5, 24, 8.5], "ice"),
               box([7.5, 8.5, 7.35], [8.5, 22, 8.65], "ice_core"), box([7, 24, 7.5], [9, 26, 8.5], "ice"),
               box([7.5, 26, 7.5], [8.5, 27.5, 8.5], "ice")]),
    "mlot_yeti": dict(
        name="Młot Yeti", boss="Yeti",
        lore=["Uderzenie odrzuca i rani wszystkich obok.", "Ciężki. Bardzo ciężki."],
        boxes=[box([7, -4, 7], [9, 14, 9], "wood"), box([6.5, -2, 6.5], [9.5, 2.5, 9.5], "fur"),
               box([6.5, 9, 6.5], [9.5, 11, 9.5], "fur"), box([2, 14, 4], [14, 22, 12], "packed_ice"),
               box([1.5, 15, 3.5], [14.5, 16.5, 12.5], "iron"), box([1.5, 19.5, 3.5], [14.5, 21, 12.5], "iron"),
               box([6.5, 22, 6.5], [9.5, 25, 9.5], "ice"), box([0.5, 16.5, 6.5], [2, 19.5, 9.5], "ice"),
               box([14, 16.5, 6.5], [15.5, 19.5, 9.5], "ice")]),
    "rozga_krampusa": dict(
        name="Rózga Krampusa", boss="Krampus",
        lore=["Trafienie podpala i wysysa życie.", "Dla bardzo niegrzecznych."],
        boxes=[box([7.5, -3, 7.5], [8.5, 0, 8.5], "chain"), box([6.5, 0, 6.5], [9.5, 6, 9.5], "leather"),
               box([6, 5, 6], [10, 7, 10], "ribbon"), box([7.6, 6, 7.6], [8.4, 27, 8.4], "twig"),
               box([6.4, 6, 7.4], [7.2, 25, 8.2], "twig", ("z", 22.5, [7, 6, 8])),
               box([8.8, 6, 7.8], [9.6, 24, 8.6], "twig", ("z", -22.5, [9, 6, 8])),
               box([7.4, 6, 6.4], [8.2, 23, 7.2], "twig", ("x", -22.5, [8, 6, 7])),
               box([7.8, 6, 8.8], [8.6, 25, 9.6], "twig", ("x", 22.5, [8, 6, 9])),
               box([7.5, 26.5, 7.5], [8.5, 27.5, 8.5], "ember")]),
    "berlo_wiedzmy": dict(
        name="Berło Lodowej Wiedźmy", boss="Lodowa Wiedźma",
        lore=["PPM: wystrzeliwuje lodowy odłamek.", "Zamraża tego, kogo trafi."],
        boxes=[box([7.25, -6, 7.25], [8.75, 20, 8.75], "staff"), box([7, 2, 7], [9, 3, 9], "silver"),
               box([7, 12, 7], [9, 13, 9], "silver"), box([6, 20, 6], [10, 22, 10], "silver"),
               box([5.5, 21, 7.5], [6.5, 24, 8.5], "silver"), box([9.5, 21, 7.5], [10.5, 24, 8.5], "silver"),
               box([6.5, 22, 6.5], [9.5, 28, 9.5], "crystal", ("y", 45, [8, 25, 8])),
               box([7.25, 28, 7.25], [8.75, 31, 8.75], "crystal", ("y", 45, [8, 29, 8]))]),
    "piernikowy_miecz": dict(
        name="Piernikowy Miecz", boss="Piernikowy Król",
        lore=["Każde trafienie leczy właściciela.", "Lekko nadgryziony."],
        boxes=[box([7, -2, 7], [9, 0, 9], "gum"), box([7.25, 0, 7.25], [8.75, 7, 8.75], "cane"),
               box([4.5, 7, 7], [11.5, 8.5, 9], "icing"), box([6.5, 8.5, 7.5], [9.5, 24, 8.5], "ginger"),
               box([6.4, 11, 7.4], [9.6, 11.6, 8.6], "icing"), box([6.4, 15, 7.4], [9.6, 15.6, 8.6], "icing"),
               box([6.4, 19, 7.4], [9.6, 19.6, 8.6], "icing"), box([7, 24, 7.5], [9, 26.5, 8.5], "ginger"),
               box([7.4, 9.5, 7.3], [8.6, 10.5, 8.7], "ribbon")]),
    "kiel_krakena": dict(
        name="Kieł Krakena", boss="Kraken",
        lore=["W wodzie i w deszczu zadaje dużo więcej.", "Daje moc przewodnika, gdy jesteś mokry."],
        boxes=[box([7, -2, 7], [9, 0, 9], "pearl"), box([7.25, 0, 7.25], [8.75, 7, 8.75], "tentacle"),
               box([5, 7, 7], [11, 8.5, 9], "dprism"), box([6.5, 8.5, 7.5], [9.5, 15, 8.5], "bone"),
               box([6.8, 14.5, 7.5], [9.2, 21, 8.5], "bone", ("z", -22.5, [8, 14.5, 8])),
               box([9.79, 20.5, 7.5], [11.19, 26, 8.5], "bone", ("z", -45, [10.49, 20.5, 8])),
               box([7.6, 8.5, 7.35], [8.4, 14, 8.65], "teal")]),
    "szabla_dziadka": dict(
        name="Szabla Dziadka do Orzechów", boss="Dziadek do Orzechów",
        lore=["Czasem trafia z trzaskiem za podwójne obrażenia.", "Guziki z prawdziwego złota."],
        boxes=[box([7, -2, 7], [9, 0, 9], "gold"), box([7.25, 0, 7.25], [8.75, 7, 8.75], "black"),
               box([9.5, 0, 7.5], [10.5, 8, 8.5], "gold"), box([8, -0.5, 7.5], [10.5, 0.5, 8.5], "gold"),
               box([5, 7, 7], [11, 8.5, 9], "gold"), box([7.5, 7.25, 6.8], [8.5, 8.25, 9.2], "ruby"),
               box([7, 8.5, 7.6], [9.5, 25, 8.4], "blade"),
               box([7.5, 24.5, 7.6], [9.5, 28, 8.4], "blade", ("z", -22.5, [8.5, 24.5, 8])),
               box([6, -3.5, 7.6], [7, 0, 8.4], "navy")]),
}

# Model jest pionowy (ostrze w gore). Vanilla "handheld" ma ukosny sprite (45 st.) obracany o Z=55, wiec
# nasz pion potrzebuje Z = 55 - 45 = 10 (pierwsza osoba: 25 - 45 = -20). Kolejnosc obrotu w MC: Z, potem Y, potem X.
DISPLAY = {
    "thirdperson_righthand": {"rotation": [0, -90, 10], "translation": [0, 3, 0.5], "scale": [0.62, 0.62, 0.62]},
    "thirdperson_lefthand": {"rotation": [0, 90, -10], "translation": [0, 3, 0.5], "scale": [0.62, 0.62, 0.62]},
    "firstperson_righthand": {"rotation": [0, -90, -20], "translation": [1.13, 2.4, 1.13], "scale": [0.5, 0.5, 0.5]},
    "firstperson_lefthand": {"rotation": [0, 90, 20], "translation": [1.13, 2.4, 1.13], "scale": [0.5, 0.5, 0.5]},
    "ground": {"rotation": [0, 0, 0], "translation": [0, 2, 0], "scale": [0.35, 0.35, 0.35]},
    "fixed": {"rotation": [0, 180, 45], "translation": [0, 0, 0], "scale": [0.5, 0.5, 0.5]},
    "head": {"rotation": [0, 0, 0], "translation": [0, 8, 0], "scale": [0.6, 0.6, 0.6]},
}

FACES = ("north", "south", "east", "west", "up", "down")


def model3d(w):
    els = []
    for b in w["boxes"]:
        e = {"from": b["from"], "to": b["to"],
             "faces": {f: {"uv": uv(b["sw"]), "texture": "#0"} for f in FACES}}
        if b["rot"]:
            ax, ang, org = b["rot"]
            e["rotation"] = {"angle": ang, "axis": ax, "origin": org}
        els.append(e)
    return els


# ------------------------------------------------------------------ ikonka: rzut modelu obrotem o -45 stopni
def corners(b):
    (x1, y1, z1), (x2, y2, z2) = b["from"], b["to"]
    pts = [(x, y, z) for x in (x1, x2) for y in (y1, y2) for z in (z1, z2)]
    if b["rot"]:
        ax, ang, (ox, oy, oz) = b["rot"]
        a = math.radians(ang)
        c, s = math.cos(a), math.sin(a)
        out = []
        for x, y, z in pts:
            x, y, z = x - ox, y - oy, z - oz
            if ax == "z":
                x, y = x * c - y * s, x * s + y * c
            elif ax == "x":
                y, z = y * c - z * s, y * s + z * c
            else:
                x, z = x * c + z * s, -x * s + z * c
            out.append((x + ox, y + oy, z + oz))
        pts = out
    a = math.radians(-45)
    c, s = math.cos(a), math.sin(a)
    return [((x - 8) * c - (y - 8) * s, (x - 8) * s + (y - 8) * c, z) for x, y, z in pts]


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def inside(poly, x, y):
    n = len(poly)
    sign = 0
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        c = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if abs(c) < 1e-9:
            continue
        if sign == 0:
            sign = 1 if c > 0 else -1
        elif (c > 0) != (sign > 0):
            return False
    return True


def icon(w):
    shapes = []
    for b in w["boxes"]:
        cs = corners(b)
        shapes.append((hull([(x, y) for x, y, _ in cs]), max(z for *_, z in cs), hexrgb(SW[b["sw"]][0])))
    xs = [p[0] for poly, _, _ in shapes for p in poly]
    ys = [p[1] for poly, _, _ in shapes for p in poly]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    k = 14.0 / span
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for py in range(16):
        for px in range(16):
            best = None
            for sx, sy in ((0.3, 0.3), (0.7, 0.3), (0.3, 0.7), (0.7, 0.7), (0.5, 0.5)):
                X = (px + sx - 8) / k + cx
                Y = (8 - (py + sy)) / k + cy
                for poly, z, col in shapes:
                    if inside(poly, X, Y) and (best is None or z > best[0]):
                        best = (z, col)
            if best:
                img.putpixel((px, py), best[1] + (255,))
    out = img.copy()
    for py in range(16):                                   # ciemny kontur jak w vanilla
        for px in range(16):
            if img.getpixel((px, py))[3] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    qx, qy = px + dx, py + dy
                    if 0 <= qx < 16 and 0 <= qy < 16 and img.getpixel((qx, qy))[3]:
                        r, g, b, _ = img.getpixel((qx, qy))
                        out.putpixel((px, py), (r // 4, g // 4, b // 4, 255))
                        break
    for py in range(16):                                   # swiatlo z lewej gory
        for px in range(16):
            r, g, b, a = img.getpixel((px, py))
            if a and (px == 0 or img.getpixel((px - 1, py))[3] == 0 or py == 0 or img.getpixel((px, py - 1))[3] == 0):
                out.putpixel((px, py), (min(255, r + 35), min(255, g + 35), min(255, b + 35), 255))
    return out


# ------------------------------------------------------------------ Futrzane Buty Yeti (zbroja na szybkosc)
BOOT_ART = [
    "................",
    "....WWWWWW......",
    "...WWWWWRWW.....",
    "....FFFFFFD.....",
    "....FFfFFFD.....",
    "....FFFFfFD.....",
    "....FfFFFFD.....",
    "....FFFFFFD.....",
    "....FFFFfFFD....",
    "....FFfFFFFFD...",
    "...FFFFFFFfFFD..",
    "..FFfFFFFFFFFFD.",
    "..FFFFFFFfFFFFD.",
    "..SSSSSSSSSSSSS.",
    "..C.C.C.........",
    "................",
]
BOOT_COL = {"W": "#f2efe8", "F": "#8a6a4a", "f": "#a8865f", "D": "#5a4129", "S": "#2f2620", "C": "#d9dde3", "R": "#c4202c"}
BOOT = dict(name="Futrzane Buty Yeti", boss="Yeti",
            lore=["+30% prędkości, na śniegu i lodzie jeszcze szybciej.", "Nie zapadasz się w sypkim śniegu."])


def boots_assets(tex, mod):
    rnd = random.Random(3)
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for y, row in enumerate(BOOT_ART):
        for x, ch in enumerate(row):
            if ch in BOOT_COL:
                r, g, b = hexrgb(BOOT_COL[ch])
                d = rnd.randint(-8, 8)
                img.putpixel((x, y), (max(0, min(255, r + d)), max(0, min(255, g + d)), max(0, min(255, b + d)), 255))
    out = img.copy()
    for y in range(16):
        for x in range(16):
            if img.getpixel((x, y))[3] == 0 and any(
                    0 <= x + dx < 16 and 0 <= y + dy < 16 and img.getpixel((x + dx, y + dy))[3]
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                out.putpixel((x, y), (30, 22, 16, 255))
    out.save(os.path.join(tex, "buty_yeti.png"))
    json.dump({"parent": "minecraft:item/generated", "textures": {"layer0": "snowsmp:item/buty_yeti"}},
              open(os.path.join(mod, "buty_yeti.json"), "w"), indent=1)
    # zbroja na modelu gracza: warstwa 1, noga (u 0..16, v 16..32), dol nogi = buty
    arm = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    for x in range(0, 16):
        for y in range(25, 32):
            r, g, b = hexrgb("#f2efe8" if y <= 26 else "#8a6a4a")
            d = rnd.randint(-14, 14)
            if y == 31:
                r, g, b = hexrgb("#2f2620")
            if y == 30 and 4 <= x < 8 and x % 2 == 0:
                r, g, b = hexrgb("#d9dde3")
            arm.putpixel((x, y), (max(0, min(255, r + d)), max(0, min(255, g + d)), max(0, min(255, b + d)), 255))
    for x in range(8, 12):                                 # podeszwa
        for y in range(16, 20):
            arm.putpixel((x, y), (47, 38, 32, 255))
    arm.putpixel((5, 25), (196, 32, 44, 255))              # dzwoneczek z przodu
    d = os.path.join(ASSETS, "textures", "models", "armor")
    os.makedirs(d, exist_ok=True)
    arm.save(os.path.join(d, "yeti_layer_1.png"))
    Image.new("RGBA", (64, 32), (0, 0, 0, 0)).save(os.path.join(d, "yeti_layer_2.png"))


def main():
    tex = os.path.join(ASSETS, "textures", "item")
    mod = os.path.join(ASSETS, "models", "item")
    os.makedirs(tex, exist_ok=True)
    os.makedirs(mod, exist_ok=True)
    texture().save(os.path.join(tex, "bronie_atlas.png"))
    for wid, w in WEAPONS.items():
        icon(w).save(os.path.join(tex, wid + "_icon.png"))
        json.dump({"credit": "SnowSMP tools/weapons.py", "texture_size": [32, 32],
                   "textures": {"0": "snowsmp:item/bronie_atlas", "particle": "snowsmp:item/" + wid + "_icon"},
                   "elements": model3d(w), "display": DISPLAY},
                  open(os.path.join(mod, wid + "_3d.json"), "w"), indent=1)
        json.dump({"parent": "minecraft:item/handheld", "textures": {"layer0": "snowsmp:item/" + wid + "_icon"}},
                  open(os.path.join(mod, wid + "_icon.json"), "w"), indent=1)
        json.dump({"loader": "neoforge:separate_transforms",
                   "base": {"parent": "snowsmp:item/" + wid + "_3d"},
                   "perspectives": {"gui": {"parent": "snowsmp:item/" + wid + "_icon"}}},
                  open(os.path.join(mod, wid + ".json"), "w"), indent=1)
    boots_assets(tex, mod)
    for lang in ("pl_pl", "en_us"):
        p = os.path.join(ASSETS, "lang", lang + ".json")
        data = json.load(open(p, encoding="utf-8"))
        for wid, w in WEAPONS.items():
            data["item.snowsmp." + wid] = w["name"]
            for i, line in enumerate(w["lore"]):
                data[f"item.snowsmp.{wid}.lore{i}"] = line
            data[f"item.snowsmp.{wid}.boss"] = "Łup: " + w["boss"]
        data["item.snowsmp.buty_yeti"] = BOOT["name"]
        data["item.snowsmp.buty_yeti.lore0"], data["item.snowsmp.buty_yeti.lore1"] = BOOT["lore"]
        data["item.snowsmp.buty_yeti.boss"] = "Łup: " + BOOT["boss"]
        data["entity.snowsmp.lodowy_odlamek"] = "Lodowy odłamek"
        json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("bronie:", ", ".join(WEAPONS))


if __name__ == "__main__":
    main()
