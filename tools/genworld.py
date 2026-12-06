"""Generator swiatow SnowSMP v2 (Minecraft 1.21.1).
Uzycie: python3 genworld.py alpy|fiordy|dolina KATALOG"""
import io, json, math, os, struct, sys, zlib
import numpy as np
from PIL import Image

N, H, Y0, SEA = 1024, 256, -64, 62
HALF = N // 2
VARIANTS = {
    "alpy":   dict(seed=24, radius=440, peak=95, ragged=0.30, hills=14, forest=0.014),
    "fiordy": dict(seed=7,  radius=450, peak=70, ragged=0.75, hills=22, forest=0.012),
    "dolina": dict(seed=12, radius=435, peak=50, ragged=0.18, hills=8,  forest=0.020),
}

# ------------------------------------------------------------------ bloki
PALETTE, IDS, CLEAR = [], {}, set()
POI = {}


def B(name, **props):
    for k, v in props.items():
        if not isinstance(v, (str, int)) or isinstance(v, bool):
            raise TypeError(f"Zla wartosc stanu {name}[{k}={v!r}]")
    key = (name, tuple(sorted((k, str(v)) for k, v in props.items())))
    if key not in IDS:
        IDS[key] = len(PALETTE)
        PALETTE.append(("minecraft:" + name, {k: str(v) for k, v in props.items()}))
    return IDS[key]


def P(name, **props):
    """Nawierzchnia: blok, na ktorym nie kladziemy sniegu."""
    b = B(name, **props)
    CLEAR.add(b)
    return b


AIR = B("air")
F = "false"
T = "true"


def ST(facing, half="bottom"):
    return dict(facing=facing, half=half, shape="straight", waterlogged=F)


def TD(facing, half="bottom", open_=F):
    return dict(facing=facing, half=half, open=open_, powered=F, waterlogged=F)


HANG = dict(hanging=T, waterlogged=F)
STAND = dict(hanging=F, waterlogged=F)
BULB = dict(lit=T, powered=F)
CAMP = dict(lit=T, signal_fire=F, facing="north", waterlogged=F)
LEAF = dict(persistent=T, distance=1, waterlogged=F)
DIRS = ["north", "east", "south", "west"]
R_OF = {"south": 0, "west": 1, "north": 2, "east": 3}   # obrot, przy ktorym lokalny przod (+v) patrzy w te strone


def rot(u, v, r):
    for _ in range(r % 4):
        u, v = -v, u
    return u, v


def facing_to(dx, dz):
    if abs(dx) >= abs(dz):
        return "east" if dx > 0 else "west"
    return "south" if dz > 0 else "north"


class World:
    def __init__(self):
        self.a = np.zeros((H, N, N), np.uint16)   # [y, z, x]
        self.be = {}

    def inside(self, x, y, z):
        return -HALF <= x < HALF and -HALF <= z < HALF and Y0 <= y < Y0 + H

    def set(self, x, y, z, b):
        if self.inside(x, y, z):
            self.a[y - Y0, z + HALF, x + HALF] = b

    def get(self, x, y, z):
        return self.a[y - Y0, z + HALF, x + HALF] if self.inside(x, y, z) else AIR

    def fill(self, x1, y1, z1, x2, y2, z2, b):
        x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2)); z1, z2 = sorted((z1, z2))
        x1, z1, y1 = max(x1, -HALF), max(z1, -HALF), max(y1, Y0)
        x2, z2, y2 = min(x2, HALF - 1), min(z2, HALF - 1), min(y2, Y0 + H - 1)
        if x1 <= x2 and y1 <= y2 and z1 <= z2:
            self.a[y1 - Y0:y2 - Y0 + 1, z1 + HALF:z2 + HALF + 1, x1 + HALF:x2 + HALF + 1] = b


class S:
    """Budowa w lokalnych wspolrzednych (u w prawo, v do przodu = lokalne poludnie), z obrotem."""

    def __init__(self, w, cx, y, cz, r, W=1, D=1):
        self.w, self.y, self.r = w, y, r % 4
        du, dv = rot(W // 2, D // 2, self.r)
        self.ox, self.oz = cx - du, cz - dv

    def pos(self, u, v):
        du, dv = rot(u, v, self.r)
        return self.ox + du, self.oz + dv

    def blk(self, name, p):
        if name == "air":
            return AIR
        p = dict(p)
        if p.get("facing") in DIRS:
            p["facing"] = DIRS[(DIRS.index(p["facing"]) + self.r) % 4]
        if self.r % 2 and p.get("axis") in ("x", "z"):
            p["axis"] = "z" if p["axis"] == "x" else "x"
        clear = p.pop("clear", False)
        return P(name, **p) if clear else B(name, **p)

    def set(self, u, y, v, name, **p):
        x, z = self.pos(u, v)
        self.w.set(x, self.y + y, z, self.blk(name, p))

    def fill(self, u1, y1, v1, u2, y2, v2, name, **p):
        b = self.blk(name, p)
        for u in range(min(u1, u2), max(u1, u2) + 1):
            for v in range(min(v1, v2), max(v1, v2) + 1):
                x, z = self.pos(u, v)
                self.w.fill(x, self.y + y1, z, x, self.y + y2, z, b)


# ------------------------------------------------------------------ teren
def noise(rng, scale):
    n = N // scale + 3
    im = Image.fromarray(rng.random((n, n)).astype(np.float32), mode="F")
    return np.array(im.resize((n * scale, n * scale), Image.BICUBIC))[:N, :N] - 0.5


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


FLATS = [(0, -6, 88, 70), (-170, 200, 40, 69), (0, 190, 38, 69), (200, -165, 42, 70), (115, 62, 12, None)]


def terrain(v, rng):
    z, x = np.mgrid[-HALF:HALF, -HALF:HALF].astype(np.float32)
    shape = noise(rng, 160) + 0.4 * noise(rng, 55) + 0.15 * noise(rng, 18)
    d = np.hypot(x, z) / v["radius"]
    land = 1.0 - d + shape * v["ragged"]
    edge = smooth((np.maximum(np.abs(x), np.abs(z)) - 465) / 35)
    land = land * (1 - edge) - 0.3 * edge
    h = SEA - 14 + 20 * smooth((land + 0.12) / 0.2)
    h += smooth(land / 0.3) * (3 + v["hills"] * np.clip(noise(rng, 90) + 0.25, 0, 1) + 3 * noise(rng, 24))
    mount = np.exp(-((x ** 2) / (2 * 95 ** 2) + ((z + 300) ** 2) / (2 * 70 ** 2)))
    ridges = np.abs(noise(rng, 30)) * 2
    h += mount * v["peak"] * (1 + 0.5 * noise(rng, 40) + 0.35 * ridges) * smooth(land / 0.15)

    def flatten(cx, cz, r, level, blend=35):
        t = smooth((r + blend - np.hypot(x - cx, z - cz)) / blend)
        h[:] = h * (1 - t) + level * t
    h = np.where(h > 140, 140 + 40 * np.tanh((h - 140) / 40), h)
    for cx, cz, r, level in FLATS:
        if level:
            flatten(cx, cz, r, level)
    for sx, sz, _, _ in METRO:
        px, pz = metro_pin(sx, sz)
        flatten(sx + px * 32, sz + pz * 32, 12, 70, 25)
    find_sites(h)
    for _, (sx, sz, sy, sr) in SITES.items():
        flatten(sx, sz, sr, sy, 25)
    lake = np.hypot((x - 170) / 1.35, z - 70) + 22 * noise(rng, 35)
    h = np.where(lake < 52, np.minimum(h, SEA - 4 + lake / 14), h)
    h = np.where((lake >= 52) & (lake < 70), np.minimum(h, SEA + 1 + (lake - 52) * 0.5), h)
    return np.rint(h).astype(np.int16), lake < 52


def base(w, h, lake, rng):
    stone, dirt, snowb = B("stone"), B("dirt"), B("snow_block")
    bands = [B(n) for n in ("stone", "andesite", "tuff", "stone", "calcite", "andesite", "diorite", "stone")]
    gy, gx = np.gradient(h.astype(float))
    slope = np.hypot(gx, gy)
    steep = slope > 1.1
    wobble = (noise(rng, 20) * 6).astype(int)
    glacier = noise(rng, 25) > 0.12
    for i in range(H):
        y = i + Y0
        layer = w.a[i]
        below = y <= h
        layer[below] = stone
        band = (y + wobble) // 3 % len(bands)
        cliff = below & steep & (y > h - 6)
        for k, b in enumerate(bands):
            layer[cliff & (band == k)] = b
        layer[below & (y > h - 4) & ~steep] = dirt
        layer[(y == h) & ~steep] = snowb
        layer[(y == h) & (h > 128)] = snowb
        layer[(y == h) & (h > 118) & glacier & steep] = B("packed_ice")
        layer[(y == h) & (h > 140) & glacier] = B("blue_ice")
        layer[(y == h) & (h <= SEA + 1)] = B("gravel")
        layer[(y > h) & (y <= SEA)] = B("water")
        if y == SEA:
            layer[(h < SEA) & (lake | (h > SEA - 8))] = B("ice")
    w.a[0] = B("bedrock")
    for name, count, top in (("coal_ore", 9000, 90), ("iron_ore", 7000, 64), ("copper_ore", 3000, 64),
                             ("gold_ore", 1400, 20), ("redstone_ore", 1600, 0), ("lapis_ore", 700, 20),
                             ("diamond_ore", 700, -10)):
        ore = B(name)
        for _ in range(count):
            x, y, z = rng.integers(2, N - 3), rng.integers(2, top - Y0), rng.integers(2, N - 3)
            blob = w.a[y:y + 2, z:z + 2, x:x + 2]
            blob[(blob == stone) & (rng.random(blob.shape) < 0.75)] = ore


def ground(h, x, z):
    return int(h[z + HALF, x + HALF])


# ------------------------------------------------------------------ male elementy
def lamppost(w, x, y, z, tall=3, light="lantern"):
    """y = wierzch gruntu."""
    w.set(x, y + 1, z, B("polished_deepslate_wall"))
    w.fill(x, y + 2, z, x, y + 1 + tall, z, B("dark_oak_fence"))
    w.set(x, y + 2 + tall, z, B(light, **STAND))


def double_lamp(w, x, y, z, along_x=True, tall=4):
    w.set(x, y + 1, z, B("polished_deepslate_wall"))
    w.fill(x, y + 2, z, x, y + 2 + tall, z, B("dark_oak_fence"))
    top = y + 2 + tall
    for k in (-1, 1):
        ax, az = (k, 0) if along_x else (0, k)
        w.set(x + ax, top, z + az, B("dark_oak_fence"))
        w.set(x + ax, top - 1, z + az, B("lantern", **HANG))
    w.set(x, top + 1, z, B("copper_bulb" if along_x else "exposed_copper_bulb", **BULB))


def bench(s, u, y, v, facing, length=3):
    for k in range(length):
        s.set(u + k, y, v, "spruce_stairs", **ST(facing))


def snowman(w, x, y, z, facing, small=False):
    w.set(x, y + 1, z, B("snow_block"))
    if not small:
        w.set(x, y + 2, z, B("snow_block"))
    w.set(x, y + (2 if small else 3), z, B("carved_pumpkin", facing=facing))


PRESENT = ["red", "green", "blue", "white", "yellow", "purple", "light_blue", "orange"]


def present(w, x, y, z, rng, tall=False):
    c = PRESENT[rng.integers(len(PRESENT))]
    rib = "white" if c != "white" else "red"
    w.set(x, y + 1, z, B(c + "_wool"))
    if tall:
        w.set(x, y + 2, z, B(c + "_wool"))
    w.set(x, y + (3 if tall else 2), z, B(rib + "_carpet"))


def string_lights(w, x1, x2, z, y_ground, along_x=True):
    """Dwa wysokie slupy i lancuch z lampkami nad ulica."""
    top = y_ground + 7
    for x in (x1, x2):
        px, pz = (x, z) if along_x else (z, x)
        w.set(px, y_ground + 1, pz, B("polished_deepslate_wall"))
        w.fill(px, y_ground + 2, pz, px, top, pz, B("dark_oak_fence"))
        w.set(px, top + 1, pz, B("lantern", **STAND))
    for i, x in enumerate(range(min(x1, x2) + 1, max(x1, x2))):
        px, pz = (x, z) if along_x else (z, x)
        w.set(px, top, pz, B("chain", axis="x" if along_x else "z"))
        if i % 2 == 0:
            w.set(px, top - 1, pz, B("soul_lantern" if i % 4 else "lantern", **HANG))


# ------------------------------------------------------------------ drzewa
def spruce(w, x, y, z, height, rng, big=False):
    leaf, log = B("spruce_leaves", **LEAF), B("spruce_log", axis="y")
    width = 0.42 if big else 0.32
    start = 3 if big else 2
    for i in range(start, height + 1):
        r = (height - i) * width + 0.4
        if i % 3 == 2:
            r *= 0.6
        rr = int(r) + 1
        for dx in range(-rr, rr + 2 if big else rr + 1):
            for dz in range(-rr, rr + 2 if big else rr + 1):
                ex = dx - 0.5 if big else dx
                ez = dz - 0.5 if big else dz
                if ex * ex + ez * ez <= r * r + rng.random() * 0.8:
                    w.set(x + dx, y + i, z + dz, leaf)
    for dx in ((0, 1) if big else (0,)):
        for dz in ((0, 1) if big else (0,)):
            w.fill(x + dx, y + 1, z + dz, x + dx, y + height - 1, z + dz, log)
            if big:
                w.set(x + dx, y, z + dz, B("podzol", snowy=T))
    w.fill(x, y + height, z, x, y + height + 1, z, leaf)


LIGHTS = ["pearlescent_froglight", "ochre_froglight", "verdant_froglight", "sea_lantern", "shroomlight",
          "redstone_block", "gold_block", "red_wool", "glowstone"]


def xmas_tree(w, x, y, z, height, rng):
    leaf = B("spruce_leaves", **LEAF)
    for i in range(2, height + 1):
        t = (i - 2) / (height - 2)
        r = (1 - t) * height * 0.34 + 0.7
        if i % 3 == 0:
            r *= 0.78
        rr = int(math.ceil(r))
        for dx in range(-rr, rr + 1):
            for dz in range(-rr, rr + 1):
                d2 = dx * dx + dz * dz
                if d2 > r * r:
                    continue
                b = leaf
                if d2 > (r - 1.3) ** 2:
                    phase = (math.atan2(dz, dx) / (2 * math.pi) + i / 9) % 1
                    if phase < 0.07:
                        b = B("ochre_froglight", axis="y") if i % 2 else B("gold_block")
                    elif rng.random() < 0.11:
                        name = LIGHTS[rng.integers(len(LIGHTS))]
                        b = B(name, axis="y") if "froglight" in name else B(name)
                w.set(x + dx, y + i, z + dz, b)
    w.fill(x, y + 1, z, x, y + height, z, B("spruce_log", axis="y"))
    top = y + height + 1
    w.fill(x, top, z, x, top + 2, z, B("gold_block"))
    w.set(x, top + 1, z, B("glowstone"))
    for f, (dx, dz) in (("east", (1, 0)), ("west", (-1, 0)), ("south", (0, 1)), ("north", (0, -1))):
        w.set(x + dx, top + 1, z + dz, B("end_rod", facing=f))
    w.set(x, top + 3, z, B("end_rod", facing="up"))


# ------------------------------------------------------------------ domy
ROOFS = {
    "deepslate_tile": ("deepslate_tile_stairs", "deepslate_tiles"),
    "spruce": ("spruce_stairs", "spruce_planks"),
    "dark_oak": ("dark_oak_stairs", "dark_oak_planks"),
    "mud_brick": ("mud_brick_stairs", "mud_bricks"),
    "red": ("red_nether_brick_stairs", "red_nether_bricks"),
    "copper": None,
}
PALETTES = [
    dict(found="cobbled_deepslate", wall="spruce_planks", frame="stripped_dark_oak_log", roof="deepslate_tile",
         floor="spruce_planks", chim="tuff_bricks"),
    dict(found="stone_bricks", wall="calcite", frame="stripped_spruce_log", roof="spruce",
         floor="oak_planks", chim="bricks"),
    dict(found="tuff_bricks", wall="bricks", frame="dark_oak_log", roof="dark_oak",
         floor="spruce_planks", chim="stone_bricks"),
    dict(found="cobblestone", wall="LOG:spruce_log", frame="stripped_spruce_log", roof="mud_brick",
         floor="spruce_planks", chim="cobblestone"),
    dict(found="polished_tuff", wall="mangrove_planks", frame="stripped_birch_log", roof="deepslate_tile",
         floor="birch_planks", chim="tuff_bricks"),
    dict(found="mud_bricks", wall="birch_planks", frame="stripped_spruce_log", roof="copper",
         floor="spruce_planks", chim="bricks"),
    dict(found="cobbled_deepslate", wall="LOG:dark_oak_log", frame="stripped_dark_oak_log", roof="spruce",
         floor="dark_oak_planks", chim="cobbled_deepslate"),
]
SANTA = dict(found="polished_tuff", wall="red_nether_bricks", frame="stripped_birch_log", roof="deepslate_tile",
             floor="cherry_planks", chim="tuff_bricks")
COPPER = ["waxed_exposed_cut_copper", "waxed_weathered_cut_copper", "waxed_oxidized_cut_copper"]


def roof_parts(kind, rng):
    if kind == "copper":
        c = COPPER[rng.integers(3)] if rng.random() < 0.85 else COPPER[1]
        return c + "_stairs", c
    return ROOFS[kind]


def house(w, cx, y, cz, r, W, D, pal, rng, storeys=1, snowy=False, tower=False, yard=0, path=0):
    """Dom z dwuspadowym dachem. Lokalny przod = v = D-1. y = poziom podlogi."""
    s = S(w, cx, y, cz, r, W, D)
    Hh = 5 if storeys == 1 else 9
    mid = D // 2
    top = Hh + mid + 1
    s.fill(-2, 1, -2, W + 1, top + 4, D + 1, "air")
    s.fill(-1, -7, -1, W, 0, D, pal["found"])
    s.fill(1, 0, 1, W - 2, 0, D - 2, pal["floor"])
    frame = pal["frame"]

    def wall(u, yy, v, along):
        if pal["wall"].startswith("LOG:"):
            s.set(u, yy, v, pal["wall"][4:], axis=along)
        else:
            s.set(u, yy, v, pal["wall"])
    for yy in range(1, Hh):
        for u in range(W):
            wall(u, yy, 0, "x"); wall(u, yy, D - 1, "x")
        for v in range(1, D - 1):
            wall(0, yy, v, "z"); wall(W - 1, yy, v, "z")
    posts_u = sorted(set([0, W - 1] + list(range(0, W - 2, 4))))
    for u in posts_u:
        for v in (0, D - 1):
            s.fill(u, 1, v, u, Hh - 1, v, frame, axis="y")
    for v in (0, mid, D - 1):
        for u in (0, W - 1):
            s.fill(u, 1, v, u, Hh - 1, v, frame, axis="y")
    for yy in ([Hh] if storeys == 1 else [4, Hh]):
        for u in range(W):
            s.set(u, yy, 0, frame, axis="x"); s.set(u, yy, D - 1, frame, axis="x")
        for v in range(D):
            s.set(0, yy, v, frame, axis="z"); s.set(W - 1, yy, v, frame, axis="z")
    if storeys == 2:
        s.fill(1, 4, 1, W - 2, 4, D - 2, pal["floor"])
    du = W // 2
    # okna z okiennicami
    for wy in ([2] if storeys == 1 else [2, 6]):
        for v, out, ov in ((0, "north", -1), (D - 1, "south", D)):
            for a, b in zip(posts_u, posts_u[1:]):
                if b - a < 3:
                    continue
                wu = (a + b) // 2
                if v == D - 1 and wy == 2 and abs(wu - du) <= 2:
                    continue
                s.fill(wu, wy, v, wu, wy + 1, v, "glass_pane")
                for su in (wu - 1, wu + 1):
                    s.fill(su, wy, ov, su, wy + 1, ov, "spruce_trapdoor", **TD(out, "bottom", T))
                s.set(wu, wy - 1, ov, "spruce_trapdoor", **TD(out, "top"))
        for u, out, ou in ((0, "west", -1), (W - 1, "east", W)):
            for wv in (mid - 2, mid + 2):
                if 1 <= wv <= D - 2:
                    s.fill(u, wy, wv, u, wy + 1, wv, "glass_pane")
                    for sv in (wv - 1, wv + 1):
                        s.fill(ou, wy, sv, ou, wy + 1, sv, "spruce_trapdoor", **TD(out, "bottom", T))
    # drzwi
    s.fill(du, 1, D - 1, du, 2, D - 1, "air")
    s.set(du, 1, D - 1, "spruce_door", facing="north", half="lower", hinge="left", open=F, powered=F)
    s.set(du, 2, D - 1, "spruce_door", facing="north", half="upper", hinge="left", open=F, powered=F)
    s.set(du, 3, D - 1, "spruce_leaves", **LEAF)
    s.set(du, 0, D + 1, "stone_brick_stairs", **ST("north"))
    for k in (-1, 1):
        s.set(du + k, 1, D, "spruce_fence")
        s.set(du + k, 2, D, "lantern", **STAND)
    # dach
    for v in range(-1, D + 1):
        dist = min(v + 1, D - v)
        yy = Hh + dist
        for u in range(-1, W + 1):
            rs, rb = roof_parts(pal["roof"], rng)
            if v == mid or snowy:
                s.set(u, yy, v, rb)
            else:
                s.set(u, yy, v, rs, **ST("north" if v > mid else "south"))
        if 0 <= v <= D - 1 and yy - 1 >= Hh + 1:
            for u in (0, W - 1):
                s.fill(u, Hh + 1, v, u, yy - 1, v, pal["wall"][4:] if pal["wall"].startswith("LOG:") else pal["wall"],
                       **({"axis": "z"} if pal["wall"].startswith("LOG:") else {}))
        if v in (-1, D):                    # podbitka okapu
            for u in range(-1, W + 1):
                s.set(u, yy - 1, v, "spruce_trapdoor", **TD("south" if v == -1 else "north", "top"))
    if top - Hh >= 3:
        for u in (0, W - 1):
            s.set(u, Hh + 2, mid, "glass_pane")
    # lampki pod okapem
    for u in range(0, W, 2):
        s.set(u, Hh - 1, D, "lantern" if u % 4 else "soul_lantern", **HANG)
    # komin
    cu = W - 3
    s.fill(cu, 1, 1, cu, top + 2, 1, pal["chim"])
    s.set(cu, top + 3, 1, "campfire", **CAMP)
    s.set(cu, 1, 1, "campfire", **dict(CAMP, facing="south"))
    for k in (-1, 1):
        s.fill(cu + k, 1, 1, cu + k, 2, 1, pal["chim"])
    # wnetrze
    beam_y = 4 if storeys == 2 else Hh
    s.fill(1, beam_y, mid, W - 2, beam_y, mid, frame, axis="x")
    for lu in sorted({max(1, W // 4), W - 1 - max(1, W // 4)}):
        s.set(lu, beam_y - 1, mid, "lantern", **HANG)
    s.set(du, 1, mid - 1, "spruce_fence")
    s.set(du, 2, mid - 1, "red_candle", candles=3, lit=T, waterlogged=F)
    s.set(du - 1, 1, mid - 1, "spruce_stairs", **ST("west"))
    s.set(du + 1, 1, mid - 1, "spruce_stairs", **ST("east"))
    rug = ["red_carpet", "green_carpet", "white_carpet"][rng.integers(3)]
    for k in (-1, 0, 1):
        for vv in (mid - 2, mid):
            if 1 <= vv <= D - 2:
                s.set(du + k, 1, vv, rug)
    bed = ["red_bed", "green_bed", "white_bed", "brown_bed"][rng.integers(4)]
    by = 5 if storeys == 2 else 1
    s.set(1, by, 2, bed, facing="north", part="head", occupied=F)
    s.set(1, by, 3, bed, facing="north", part="foot", occupied=F)
    for u in range(3, cu - 1):
        s.fill(u, 1, 1, u, 2, 1, "bookshelf")
    s.set(W - 2, 1, D - 2, "crafting_table")
    s.set(W - 2, 1, D - 3, "barrel", facing="up", open=F)
    s.fill(1, 1, D - 2, 1, 2, D - 2, "spruce_leaves", **LEAF)
    s.set(1, 3, D - 2, "ochre_froglight", axis="y")
    s.set(2, 1, D - 2, "red_wool"); s.set(2, 2, D - 2, "white_carpet")
    if storeys == 2:
        s.fill(W - 2, 1, 1, W - 2, 4, 1, "ladder", facing="south", waterlogged=F)
        s.set(W - 3, 5, D - 2, "lantern", **STAND)
    # wieza
    if tower:
        th = Hh + 9
        s.fill(-4, -7, D - 6, 0, 0, D, pal["found"])
        s.fill(-4, 1, D - 6, 0, th, D, pal["wall"])
        s.fill(-3, 1, D - 5, -1, th, D - 1, "air")
        for cu_, cv_ in ((-4, D - 6), (0, D - 6), (-4, D), (0, D)):
            s.fill(cu_, 1, cv_, cu_, th, cv_, frame, axis="y")
        for yy in range(3, th - 1, 4):
            s.fill(-2, yy, D, -2, yy + 1, D, "glass_pane")
            s.fill(-4, yy, D - 3, -4, yy + 1, D - 3, "glass_pane")
        for k in range(0, 4):
            yy = th + 1 + k
            for u in range(-5 + k, 2 - k):
                s.set(u, yy, D - 7 + k, "deepslate_tile_stairs", **ST("south"))
                s.set(u, yy, D + 1 - k, "deepslate_tile_stairs", **ST("north"))
            for v in range(D - 6 + k, D + 1 - k):
                s.set(-5 + k, yy, v, "deepslate_tile_stairs", **ST("east"))
                s.set(1 - k, yy, v, "deepslate_tile_stairs", **ST("west"))
        s.fill(-2, th + 5, D - 3, -2, th + 6, D - 3, "gold_block")
        s.set(-2, th + 7, D - 3, "lightning_rod", facing="up", powered=F, waterlogged=F)
        s.set(-2, th + 4, D - 3, "deepslate_tiles")
        s.set(-2, th - 1, D - 3, "copper_bulb", **BULB)
    # podworko i sciezka
    if yard:
        for u in range(-2, W + 2):
            for v in (D + 1 + yard,):
                if u != du:
                    s.set(u, 0, v, "spruce_fence")
        for v in range(D + 1, D + 1 + yard):
            s.set(-2, 0, v, "spruce_fence"); s.set(W + 1, 0, v, "spruce_fence")
        s.set(du, 0, D + 1 + yard, "spruce_fence_gate", facing="north", in_wall=F, open=F, powered=F)
        if rng.random() < 0.6:
            sx, sz = s.pos(1, D + 2)
            snowman(w, sx, y - 1, sz, DIRS[(2 + s.r) % 4])
        else:
            sx, sz = s.pos(W - 2, D + 2)
            spruce(w, sx, y - 1, sz, 6, rng)
    for v in range(D + 2, D + 2 + path):
        s.set(du, -1, v, "dirt_path", clear=True)
        if v > D + 2:
            s.set(du - 1, -1, v, "coarse_dirt", clear=True)
            s.set(du + 1, -1, v, "packed_mud", clear=True)
    return s


def tavern_sign(s, u, y, v):
    s.set(u, y, v - 1, "stripped_spruce_log", axis="z")
    s.set(u, y, v, "spruce_fence"); s.set(u, y, v + 1, "spruce_fence")
    s.set(u, y - 1, v + 1, "chain", axis="y")


# ------------------------------------------------------------------ wioska
def plaza(w, cx, cz, y, r, rng):
    mats = [P("polished_andesite"), P("stone_bricks"), P("polished_tuff"), P("tuff_bricks")]
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            d = math.hypot(dx, dz)
            if d > r + 0.4:
                continue
            ang = math.degrees(math.atan2(dz, dx)) % 45
            if d > r - 1.2:
                b = P("polished_deepslate")
            elif (ang < 3 or ang > 42) and d > 5:
                b = P("chiseled_tuff")
            else:
                b = mats[int(d / 2.5) % 4]
            w.set(cx + dx, y, cz + dz, b)
            w.fill(cx + dx, y + 1, cz + dz, cx + dx, y + 14, cz + dz, AIR)


def street(w, x1, z1, x2, z2, y, rng):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1):
            r = rng.random()
            b = P("dirt_path") if r < 0.55 else P("coarse_dirt") if r < 0.75 else P("packed_mud") if r < 0.9 else P("gravel")
            w.set(x, y, z, b)
            w.fill(x, y + 1, z, x, y + 6, z, AIR)


def well(w, x, y, z):
    s = S(w, x, y, z, 0, 5, 5)
    s.fill(0, 1, 0, 4, 1, 4, "mossy_cobblestone")
    s.fill(1, 0, 1, 3, 1, 3, "water")
    s.fill(1, -3, 1, 3, -1, 3, "water")
    for u, v in ((0, 0), (4, 0), (0, 4), (4, 4)):
        s.fill(u, 2, v, u, 3, v, "spruce_fence")
    s.fill(0, 4, 0, 4, 4, 4, "spruce_slab", type="bottom", waterlogged=F)
    s.fill(1, 5, 1, 3, 5, 3, "spruce_slab", type="bottom", waterlogged=F)
    s.set(2, 3, 2, "lantern", **HANG)


def gazebo(w, x, y, z, rng):
    for dx in range(-5, 6):
        for dz in range(-5, 6):
            if dx * dx + dz * dz <= 26:
                w.set(x + dx, y, z + dz, P("spruce_planks"))
                w.fill(x + dx, y + 1, z + dz, x + dx, y + 8, z + dz, AIR)
    for a in range(0, 360, 60):
        px, pz = x + round(4 * math.cos(math.radians(a))), z + round(4 * math.sin(math.radians(a)))
        w.fill(px, y + 1, pz, px, y + 4, pz, B("stripped_spruce_log", axis="y"))
    for k, rr in enumerate((5, 4, 3, 2, 1)):
        for dx in range(-rr, rr + 1):
            for dz in range(-rr, rr + 1):
                if rr - 1 < math.hypot(dx, dz) <= rr + 0.4 or (rr == 1 and abs(dx) + abs(dz) <= 1):
                    w.set(x + dx, y + 5 + k, z + dz, B("deepslate_tiles"))
    w.set(x, y + 4, z, B("copper_bulb", **BULB))
    w.set(x, y + 10, z, B("gold_block"))
    for a in range(0, 360, 60):
        px, pz = x + round(4 * math.cos(math.radians(a + 30))), z + round(4 * math.sin(math.radians(a + 30)))
        w.set(px, y + 4, pz, B("lantern", **HANG))
    w.set(x, y + 1, z, B("spruce_fence")); w.set(x, y + 2, z, B("red_candle", candles=4, lit=T, waterlogged=F))


def bonfire(w, x, y, z):
    for dx in range(-4, 5):
        for dz in range(-4, 5):
            if dx * dx + dz * dz <= 18:
                w.set(x + dx, y, z + dz, P("cobblestone" if dx * dx + dz * dz > 4 else "mossy_cobblestone"))
    w.set(x, y + 1, z, B("campfire", **dict(CAMP, signal_fire=T)))
    s = S(w, x, y + 1, z, 0)
    bench(s, -1, 0, -3, "north"); bench(s, -1, 0, 3, "south")
    s2 = S(w, x, y + 1, z, 1)
    bench(s2, -1, 0, -3, "north"); bench(s2, -1, 0, 3, "south")
    for dz in range(-2, 3):
        w.fill(x + 7, y + 1, z + dz, x + 7, y + 2, z + dz, B("spruce_log", axis="x"))
        w.fill(x + 8, y + 1, z + dz, x + 8, y + 2, z + dz, B("spruce_log", axis="x"))


def ice_sculpture(w, x, y, z):
    for k, rr in enumerate((3, 3, 2, 2, 2, 1, 1, 1, 0, 0)):
        for dx in range(-rr, rr + 1):
            for dz in range(-rr, rr + 1):
                if dx * dx + dz * dz <= rr * rr + 1:
                    w.set(x + dx, y + 1 + k, z + dz, B("blue_ice" if (k + dx) % 3 else "packed_ice"))
    w.set(x, y + 11, z, B("sea_lantern"))
    for dx, dz in ((-2, 6), (0, 6), (2, 6)):
        snowman(w, x + dx, y, z + dz, "south", small=dx != 0)


def sleigh(w, x, y, z):
    s = S(w, x, y, z, 1, 1, 1)
    for v in (-1, 1):
        s.fill(-3, 1, v, 2, 1, v, "chain", axis="x")
        s.set(3, 2, v, "gold_block"); s.set(-4, 1, v, "gold_block")
    s.fill(-3, 2, -1, 2, 2, 1, "red_wool")
    s.fill(-3, 3, -1, -3, 4, 1, "red_wool")
    s.fill(2, 3, -1, 2, 3, 1, "red_wool")
    s.fill(-2, 3, 0, 1, 3, 0, "red_carpet")
    for u in range(-3, 3):
        for v in (-1, 1):
            s.set(u, 3, v, "red_wool" if u in (-3, 2) else "gold_block" if u % 2 else "red_wool")
    for u, c in ((-2, "green_wool"), (-1, "blue_wool"), (-2, "yellow_wool")):
        s.set(u, 4 if c == "yellow_wool" else 3, 0, c)


def village(w, h, rng):
    y = 70
    plaza(w, 0, 0, y, 18, rng)
    street(w, -2, -70, 2, -19, y, rng); street(w, -2, 19, 2, 68, y, rng)
    street(w, -68, -2, -19, 2, y, rng); street(w, 19, -2, 68, 2, y, rng)
    # choinka i okolice
    for dx in range(-5, 6):
        for dz in range(-5, 6):
            d = math.hypot(dx, dz)
            if d <= 4.4:
                w.set(dx, y, dz, B("snow_block"))
            elif d <= 5.4:
                w.set(dx, y + 1, dz, B("tuff_brick_wall"))
    xmas_tree(w, 0, y, 0, 30, rng)
    for a in range(0, 360, 24):
        px, pz = round(3.3 * math.cos(math.radians(a))), round(3.3 * math.sin(math.radians(a)))
        if abs(px) + abs(pz) > 1:
            present(w, px, y, pz, rng, tall=a % 48 == 0)
    for a in range(22, 360, 45):
        lamppost(w, round(15 * math.cos(math.radians(a))), y, round(15 * math.sin(math.radians(a))), 3)
    for a in range(0, 360, 90):
        sp = S(w, round(10 * math.cos(math.radians(a))), y + 1, round(10 * math.sin(math.radians(a))), [3, 0, 1, 2][a // 90])
        bench(sp, -1, 0, 0, "south")
    # domy wzdluz ulic
    pals = list(range(len(PALETTES)))
    rng.shuffle(pals)
    k = 0
    arms = [((0, -1), (-28, -45)), ((0, 1), (28, 45, 62)), ((1, 0), (28, 45, 62)), ((-1, 0), (28, 45, 62))]
    for (ax, az), dists in arms:
        for dist in dists:
            for side in (-1, 1):
                along = abs(dist)
                if ax == 0:
                    cx, cz = side * 16, az * along
                    face = "east" if side < 0 else "west"
                else:
                    cx, cz = ax * along, side * 16
                    face = "south" if side < 0 else "north"
                r = R_OF[face]
                special = None
                if (ax, az, dist, side) == (1, 0, 28, -1):
                    special = "karczma"
                if (ax, az, dist, side) == (-1, 0, 28, 1):
                    special = "warsztat"
                if special == "karczma":
                    pal = dict(PALETTES[6]); W, D, st = 13, 9, 2
                elif special == "warsztat":
                    pal = dict(PALETTES[5]); W, D, st = 13, 9, 1
                else:
                    pal = PALETTES[pals[k % len(pals)]]; k += 1
                    W = int(rng.choice([9, 9, 11, 11]))
                    D = int(rng.choice([7, 9])); st = 2 if rng.random() < 0.35 else 1
                mid = D // 2
                gap = 16 - mid - 1 - 3
                s = house(w, cx, y + 1, cz, r, W, D, pal, rng, storeys=st, snowy=rng.random() < 0.4,
                          yard=4 if gap >= 7 and not special else 0, path=gap)
                if special == "karczma":
                    tavern_sign(s, W // 2 + 3, 4, D)
                    s.set(W // 2 + 3, 2, D + 1, "barrel", facing="south", open=F)
                    for u in (1, 3, W - 2, W - 4):
                        s.set(u, 1, D + 2, "spruce_fence"); s.set(u, 2, D + 2, "lantern", **STAND)
                if special == "warsztat":
                    for u, bl in ((2, "anvil"), (4, "smithing_table"), (6, "loom"), (8, "stonecutter"), (10, "grindstone")):
                        props = dict(facing="north") if bl in ("anvil", "loom", "stonecutter") else {}
                        if bl == "grindstone":
                            props = dict(face="floor", facing="north")
                        s.set(u, 1, 2, bl, **props)
    # dom Mikolaja + sanie
    house(w, 0, y + 1, -78, 0, 19, 13, SANTA, rng, storeys=2, tower=True, path=0)
    sleigh(w, 9, y, -64)
    for dz in range(-70, -64):
        for dx in (-2, -1, 0, 1, 2):
            w.set(dx, y, dz, P("polished_tuff" if dx in (-2, 2) else "tuff_bricks"))
    # latarnie i lampki nad ulicami
    for dist in range(22, 68, 9):
        for sgn in (-1, 1):
            if dist <= 66:
                lamppost(w, 4, y, sgn * dist, 3); lamppost(w, -4, y, sgn * dist + 4 * sgn, 3)
                lamppost(w, sgn * dist, y, 4, 3); lamppost(w, sgn * dist + 4 * sgn, y, -4, 3)
    for dist in (36, 53):
        for sgn in (-1, 1):
            string_lights(w, -5, 5, sgn * dist, y, along_x=True)
            string_lights(w, -5, 5, sgn * dist, y, along_x=False)
    # rogi wioski
    well(w, 40, y, -40)
    spruce(w, 46, y, -32, 9, rng); spruce(w, 33, y, -48, 8, rng)
    ice_sculpture(w, -40, y, -42)
    gazebo(w, -40, y, 40, rng)
    bonfire(w, 40, y, 40)
    for x, z in ((-52, 52), (-30, 55), (55, 28), (52, -55), (-55, -28), (30, 52)):
        spruce(w, x, y, z, int(rng.integers(8, 13)), rng, big=rng.random() < 0.3)


# ------------------------------------------------------------------ jarmark
GOODS = ["cake", "decorated_pot", "red_candle", "lantern", "pumpkin", "melon", "hay_block", "honey_block"]


def market(w, rng):
    cx, cz, y = 0, 190, 69
    plaza(w, cx, cz, y, 31, rng)
    xmas_tree(w, cx, y, cz, 20, rng)
    for a in range(0, 360, 30):
        present(w, cx + round(3 * math.cos(math.radians(a))), y, cz + round(3 * math.sin(math.radians(a))), rng)
    stripes = [("red_wool", "white_wool"), ("green_wool", "white_wool"), ("red_wool", "green_wool"),
               ("blue_wool", "white_wool")]
    for i, a in enumerate(range(0, 360, 36)):
        t = math.radians(a)
        px, pz = cx + round(20 * math.cos(t)), cz + round(20 * math.sin(t))
        r = R_OF[facing_to(cx - px, cz - pz)]
        s = S(w, px, y, pz, r, 7, 5)
        s.fill(0, 1, 0, 6, 6, 5, "air")
        s.fill(0, 0, 0, 6, 0, 4, "spruce_planks", clear=True)
        for u in (0, 6):
            for v in (0, 4):
                s.fill(u, 1, v, u, 3, v, "stripped_spruce_log", axis="y")
        for u in range(1, 6):
            s.set(u, 1, 3, "spruce_planks" if u % 2 else "barrel", **({} if u % 2 else dict(facing="up", open=F)))
            s.set(u, 1, 0, "barrel", facing="south", open=F); s.set(u, 2, 0, "barrel", facing="south", open=F)
            g = GOODS[rng.integers(len(GOODS))]
            props = {"cake": dict(bites=0), "decorated_pot": dict(facing="south", cracked=F, waterlogged=F),
                     "red_candle": dict(candles=4, lit=T, waterlogged=F), "lantern": STAND,
                     "hay_block": dict(axis="y")}.get(g, {})
            s.set(u, 2, 3, g, **props)
        c1, c2 = stripes[i % len(stripes)]
        for u in range(-1, 8):
            col = c1 if u % 2 else c2
            s.fill(u, 4, 0, u, 4, 3, col)
            s.set(u, 4, 4, col.replace("wool", "carpet"))
            s.set(u, 3, 5, "spruce_trapdoor", **TD("north", "top"))
            s.set(u, 5, 1, col)
        for u in (1, 5):
            s.set(u, 3, 3, "lantern", **HANG)
        if i % 3 == 0:
            s.set(3, 1, 3, "water_cauldron", level=3)
    for a in range(18, 360, 36):
        t = math.radians(a)
        double_lamp(w, cx + round(28 * math.cos(t)), y, cz + round(28 * math.sin(t)), along_x=a % 72 == 18)
    for a in range(0, 360, 45):
        t = math.radians(a)
        sb = S(w, cx + round(10 * math.cos(t)), y + 1, cz + round(10 * math.sin(t)),
               R_OF[facing_to(math.cos(t), math.sin(t))])
        bench(sb, -1, 0, 0, "south")


# ------------------------------------------------------------------ arena
def arena(w, rng):
    cx, cz, y = -170, 200, 69
    seat_mat = B("tuff_bricks")
    for dx in range(-36, 37):
        for dz in range(-36, 37):
            d = math.hypot(dx, dz)
            x, z = cx + dx, cz + dz
            ang = math.degrees(math.atan2(dz, dx)) % 360
            gate = min(abs(ang - g) for g in (0, 90, 180, 270, 360)) < 5.5
            if d <= 21.5:
                w.set(x, y, z, B("snow_block"))
                w.fill(x, y + 1, z, x, y + 22, z, AIR)
            elif d <= 22.5:                                   # balustrada
                w.fill(x, y - 3, z, x, y + 3, z, B("polished_tuff"))
                w.set(x, y + 2, z, B("chiseled_tuff_bricks"))
                if int(ang) % 20 == 0:
                    w.set(x, y + 2, z, B("copper_bulb", **BULB))
            elif d <= 30.5:                                   # trybuny
                t = int(d - 22.5) + 1
                w.fill(x, y - 3, z, x, y + 2 + t, z, seat_mat)
                w.set(x, y + 3 + t, z, B("tuff_brick_stairs", **ST(facing_to(dx, dz))))
                w.fill(x, y + 4 + t, z, x, y + 22, z, AIR)
            elif d <= 32.5:                                   # mur zewnetrzny z arkadami
                outer = d > 31.5
                w.fill(x, y - 3, z, x, y + 13, z, B("tuff_bricks" if outer else "stone_bricks"))
                seg = int(ang) % 12
                if outer and not gate:
                    if 3 <= seg <= 8:
                        w.fill(x, y + 1, z, x, y + 4, z, AIR)          # luk parteru
                        w.set(x, y + 5, z, B("chiseled_tuff_bricks" if seg in (5, 6) else "tuff_brick_slab", type="top", waterlogged=F)
                              if seg not in (5, 6) else B("chiseled_tuff_bricks"))
                        w.fill(x, y + 8, z, x, y + 10, z, B("waxed_copper_grate") if 4 <= seg <= 7 else B("tuff_bricks"))
                    w.set(x, y + 6, z, B("polished_tuff"))
                    w.set(x, y + 12, z, B("polished_tuff"))
                if outer and int(ang * 2) % 6 < 3:
                    w.set(x, y + 14, z, B("tuff_bricks"))              # blanki
                w.fill(x, y + 15, z, x, y + 22, z, AIR)
            elif d <= 33.5 and int(ang) % 12 in (0, 1):       # przypory
                w.fill(x, y - 3, z, x, y + 12, z, B("polished_tuff"))
                w.set(x, y + 13, z, B("copper_bulb", **BULB))
            elif d <= 36:
                w.set(x, y, z, P("polished_andesite"))
                w.fill(x, y + 1, z, x, y + 15, z, AIR)
            if gate and 21.5 < d <= 36:
                w.fill(x, y + 1, z, x, y + 6, z, AIR)
                w.set(x, y, z, P("polished_tuff"))
                if d <= 32.5:
                    w.set(x, y + 7, z, B("chiseled_tuff_bricks"))
    for a in range(6, 360, 30):                               # banery
        t = math.radians(a)
        bx, bz = cx + round(33.6 * math.cos(t)), cz + round(33.6 * math.sin(t))
        w.set(bx, y + 10, bz, B(("red" if a % 60 == 6 else "white") + "_wall_banner",
                                facing=facing_to(math.cos(t), math.sin(t))))
    for dx, dz, bl in ((-9, -8, "snow_block"), (9, -8, "packed_ice"), (-9, 8, "packed_ice"), (9, 8, "snow_block"),
                       (0, -14, "spruce_log"), (0, 14, "spruce_log"), (-15, 0, "snow_block"), (15, 0, "snow_block")):
        for k in range(-2, 3):
            px, pz = (cx + dx + k, cz + dz) if abs(dz) >= abs(dx) else (cx + dx, cz + dz + k)
            w.fill(px, y + 1, pz, px, y + 2, pz, B(bl, axis="x") if bl == "spruce_log" else B(bl))
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            if dx * dx + dz * dz <= 10:
                w.set(cx + dx, y + 1, cz + dz, B("polished_tuff"))
    w.set(cx, y + 2, cz, B("bell", attachment="floor", facing="north", powered=F))


# ------------------------------------------------------------------ metro (pod ziemia)
MY = 48
METRO = [(0, -250, "Szczyt", "red"), (60, 250, "Jarmark", "lime"), (-270, 0, "Las", "orange"),
         (270, 0, "Jezioro", "light_blue")]


def metro_pin(sx, sz):
    return (0, -int(np.sign(sz))) if abs(sz) == 250 else (-int(np.sign(sx)), 0)


def loop_cells():
    X, Z = 270, 250
    cells = [(x, -Z, "east_west") for x in range(-X + 1, X)]
    cells += [(X, -Z, "south_west")] + [(X, z, "north_south") for z in range(-Z + 1, Z)]
    cells += [(X, Z, "north_west")] + [(x, Z, "east_west") for x in range(X - 1, -X, -1)]
    cells += [(-X, Z, "north_east")] + [(-X, z, "north_south") for z in range(Z - 1, -Z, -1)]
    cells += [(-X, -Z, "south_east")]
    return cells


def perps(shape):
    if shape == "east_west":
        return [(0, 1)]
    if shape == "north_south":
        return [(1, 0)]
    return [(0, 1), (1, 0)]


def metro_tunnel(w):
    cells = loop_cells()
    seal = B("deepslate")
    soft = {AIR, B("water"), B("ice"), B("gravel"), B("dirt"), B("snow_block")}
    for x, z, shape in cells:                                   # 1: szczelna obudowa
        for ax, az in perps(shape):
            for k in range(-4, 5):
                px, pz = x + ax * k, z + az * k
                for y in range(MY - 2, MY + 8):
                    if (abs(k) == 4 or y in (MY - 2, MY + 7)) and w.get(px, y, pz) in soft:
                        w.set(px, y, pz, seal)
    for i, (x, z, shape) in enumerate(cells):                   # 2: wnetrze
        for ax, az in perps(shape):
            for k in range(-3, 4):
                px, pz = x + ax * k, z + az * k
                w.set(px, MY - 1, pz, B("polished_deepslate" if k == 0 else "deepslate_tiles"))
                w.set(px, MY + 6, pz, B("sea_lantern") if abs(k) <= 0 and i % 12 == 6 else B("tuff_bricks"))
                if abs(k) == 3:
                    w.fill(px, MY, pz, px, MY + 5, pz, B("deepslate_tiles"))
                    w.set(px, MY + 2, pz, B("polished_deepslate"))
                    if i % 12 == 0:
                        w.set(px, MY + 3, pz, B("waxed_copper_bulb", **BULB))
                else:
                    w.fill(px, MY, pz, px, MY + 5, pz, AIR)
                    if abs(k) == 2:
                        w.set(px, MY, pz, B("deepslate_tile_slab", type="bottom", waterlogged=F))
    POI.setdefault("ujecia", []).append(["30_metro_tunel", [100, MY + 3, -251], [140, MY + 2, -250], "dzien"])


def metro_rails(w):
    for i, (x, z, shape) in enumerate(loop_cells()):
        if shape in ("east_west", "north_south") and i % 8 == 0:
            w.set(x, MY - 1, z, B("redstone_block"))
            w.set(x, MY, z, P("powered_rail", shape=shape, powered=T, waterlogged=F))
        else:
            w.set(x, MY, z, P("rail", shape=shape, waterlogged=F))


def S_sign(s, u, y, v, facing, lines):
    x, z = s.pos(u, v)
    s.set(u, y, v, "dark_oak_wall_sign", facing=facing, waterlogged=F)
    msgs = [json.dumps({"text": t, "bold": i == 1}) for i, t in enumerate(lines)]
    empty = [json.dumps({"text": ""})] * 4
    s.w.be[(x, s.y + y, z)] = {"front_text": {"messages": msgs, "color": "white", "has_glowing_text": Byte(1)},
                               "back_text": {"messages": empty, "color": "black", "has_glowing_text": Byte(0)},
                               "is_waxed": Byte(1)}


def S_chest(s, u, y, v, facing, loot):
    x, z = s.pos(u, v)
    s.set(u, y, v, "chest", facing=facing, type="single", waterlogged=F)
    s.w.be[(x, s.y + y, z)] = {"LootTable": loot}


M_LETTER = ["X...X", "XX.XX", "X.X.X", "X...X", "X...X"]


def metro_station(w, h, sx, sz, name, color):
    pin = metro_pin(sx, sz)
    s = S(w, sx, 0, sz, R_OF[facing_to(*pin)])
    Y = MY
    s.fill(-23, Y - 2, -9, 23, Y + 11, 9, "deepslate")
    s.fill(-22, Y - 1, -8, 22, Y - 1, 8, "polished_deepslate")
    s.fill(-22, Y, -7, 22, Y + 9, 7, "air")
    s.fill(-22, Y + 10, -8, 22, Y + 10, 8, "polished_deepslate")
    for u in range(-21, 22, 3):
        for v in (-5, 0, 5):
            s.set(u, Y + 10, v, "sea_lantern")
    for v in (-8, 8):
        s.fill(-22, Y, v, 22, Y + 9, v, "calcite")
        s.fill(-22, Y, v, 22, Y + 1, v, "polished_deepslate")
        s.fill(-22, Y + 4, v, 22, Y + 4, v, color + "_concrete")
        s.fill(-22, Y + 9, v, 22, Y + 9, v, "polished_deepslate")
        s.fill(-22, Y + 9, v - int(np.sign(v)), 22, Y + 9, v - int(np.sign(v)), "polished_deepslate")
    for sg in (-1, 1):
        for v in range(2, 8):
            for u in range(-22, 23):
                b = "smooth_stone" if v == 2 else "yellow_terracotta" if v == 3 else \
                    ("polished_andesite" if (u + v) % 2 else "smooth_stone")
                s.set(u, Y, sg * v, b, clear=True)
        for u in range(-16, 17, 8):
            s.fill(u, Y + 1, sg * 5, u, Y + 8, sg * 5, "polished_deepslate")
            s.set(u, Y + 9, sg * 5, "chiseled_tuff_bricks")
            s.set(u, Y + 6, sg * 5, "waxed_copper_bulb", **BULB)
        for u0 in (-14, -6, 2, 10):
            bench(s, u0, Y + 1, sg * 7, "south" if sg > 0 else "north", 3)
        for u in (-18, 0, 18):
            S_sign(s, u, Y + 3, sg * 7, "north" if sg > 0 else "south", ["", "STACJA", name.upper(), "Metro SnowSMP"])
        s.fill(-3, Y + 6, sg * 7, 3, Y + 7, sg * 7, color + "_concrete")
    for u in (-22, 22):
        s.fill(u, Y - 1, -8, u, Y + 10, 8, "polished_deepslate")
        s.fill(u, Y, -3, u, Y + 6, 3, "chiseled_tuff_bricks")
        s.fill(u, Y, -2, u, Y + 5, 2, "air")
        s.fill(u, Y - 1, -2, u, Y - 1, 2, "deepslate_tiles")
    # wyjscie: schody i pawilon
    s.fill(-1, Y + 1, 8, 1, Y + 4, 8, "air")
    L = 1
    while True:
        gx, gz = s.pos(0, 8 + L)
        if Y + L >= ground(h, gx, gz) or L > 40:
            break
        L += 1
    for i in range(1, L + 1):
        v = 8 + i
        s.fill(-2, Y + i - 2, v, 2, Y + i + 5, v, "deepslate")
        s.fill(-2, Y + i, v, -2, Y + i + 4, v, "calcite"); s.fill(2, Y + i, v, 2, Y + i + 4, v, "calcite")
        s.set(-2, Y + i, v, "polished_deepslate"); s.set(2, Y + i, v, "polished_deepslate")
        s.fill(-1, Y + i, v, 1, Y + i, v, "polished_andesite_stairs", **ST("south"))
        s.fill(-1, Y + i + 1, v, 1, Y + i + 4, v, "air")
        s.fill(-1, Y + i + 5, v, 1, Y + i + 5, v, "polished_deepslate")
        if i % 4 == 0:
            s.set(-2, Y + i + 3, v, "waxed_copper_bulb", **BULB); s.set(2, Y + i + 3, v, "waxed_copper_bulb", **BULB)
    top = Y + L
    v0, v1 = 8 + L - 5, 8 + L + 5
    s.fill(-5, top + 1, v0, 5, top + 14, v1 + 8, "air")
    s.fill(-5, top - 3, v1 - 4, 5, top, v1 + 8, "polished_andesite", clear=True)
    s.fill(-4, top - 1, v0, 4, top - 1, v1, "stone_bricks")
    for i in range(max(1, L - 5), L + 1):                   # schody w pawilonie bez sufitu
        s.fill(-1, Y + i + 1, 8 + i, 1, top + 5, 8 + i, "air")
        s.fill(-2, Y + i + 1, 8 + i, -2, top, 8 + i, "polished_deepslate"); s.fill(2, Y + i + 1, 8 + i, 2, top, 8 + i, "polished_deepslate")
        s.set(-2, top + 1, 8 + i, "iron_bars"); s.set(2, top + 1, 8 + i, "iron_bars")
    for u in (-4, 4):
        for v in range(v0, v1 + 1):
            post = (v - v0) % 4 == 0 or v in (v0, v1)
            s.fill(u, top + 1, v, u, top + 4, v, "waxed_cut_copper" if post else "glass_pane")
    for u in range(-4, 5):
        s.fill(u, top + 1, v0, u, top + 4, v0, "calcite")
        if abs(u) >= 2:
            s.fill(u, top + 1, v1, u, top + 4, v1, "waxed_cut_copper" if abs(u) == 4 else "glass_pane")
    s.fill(-5, top + 5, v0 - 1, 5, top + 5, v1 + 1, "waxed_weathered_cut_copper_slab", type="bottom", waterlogged=F)
    s.fill(-4, top + 5, v0, 4, top + 5, v1, "waxed_weathered_cut_copper")
    s.set(0, top + 4, v1 - 3, "lantern", **HANG)
    s.fill(-3, top + 6, v1, 3, top + 12, v1, "white_concrete")
    for r_, row in enumerate(M_LETTER):
        for c_, ch in enumerate(row):
            if ch == "X":
                s.set(c_ - 2, top + 11 - r_, v1, "red_concrete")
    s.fill(-3, top + 6, v1 - 1, 3, top + 6, v1 - 1, "polished_deepslate")
    for u in (-6, 6):
        gx, gz = s.pos(u, v1 + 4)
        lamppost(w, gx, top, gz, 3)
    S_sign(s, 0, top + 3, v1 + 1, "south", ["", "METRO", name.upper(), ""])
    s.set(0, top + 3, v1, "waxed_cut_copper")
    POI.setdefault("pawilony", []).append(list(s.pos(0, v1 + 6)))
    cam, tgt = s.pos(-19, -5), s.pos(10, 4)
    POI.setdefault("ujecia", []).append([f"31_metro_{name.lower()}", [cam[0], Y + 6, cam[1]], [tgt[0], Y + 3, tgt[1]], "dzien"])
    cam, tgt = s.pos(9, v1 + 16), s.pos(0, v1 - 2)
    POI["ujecia"].append([f"32_wejscie_{name.lower()}", [cam[0], top + 7, cam[1]], [tgt[0], top + 5, tgt[1]], "dzien"])


# ------------------------------------------------------------------ lochy
DUNGEONS = [("wiedzma", -340, -120, 22), ("krampus", -310, 180, 30), ("piernik", 330, 170, 46),
            ("balwan", 320, -230, 46), ("palac", -120, 360, 46)]
SITES = {}


def find_sites(h):
    for name, x, z, r in DUNGEONS:
        for _ in range(40):
            g = h[z - r + HALF:z + r + HALF:3, x - r + HALF:x + r + HALF:3]
            if g.min() > SEA + 4 and g.max() < 120:
                break
            x, z = int(x * 0.96), int(z * 0.96)
        SITES[name] = (x, z, int(np.clip(np.median(g), SEA + 5, 105)), r)


def chest_w(w, x, y, z, facing, loot):
    w.set(x, y, z, B("chest", facing=facing, type="single", waterlogged=F))
    w.be[(x, y, z)] = {"LootTable": loot}


def boss_hall(s, u0, v0, W, D, Ht, m, rng):
    s.fill(u0, -1, v0, u0 + W - 1, Ht + 1, v0 + D - 1, m["wall"])
    s.fill(u0 + 1, 1, v0 + 1, u0 + W - 2, Ht, v0 + D - 2, "air")
    for u in range(u0 + 1, u0 + W - 1):
        for v in range(v0 + 1, v0 + D - 1):
            s.set(u, 0, v, m["floor"][(u + v) % 2], clear=True)
    for u in (u0 + 4, u0 + W - 5):
        for v in range(v0 + 4, v0 + D - 3, 6):
            s.fill(u, 1, v, u, Ht, v, m["pillar"], **({"axis": "y"} if "pillar" in m["pillar"] or "log" in m["pillar"] else {}))
            s.set(u, Ht - 3, v + 1, m["light"], **m.get("light_p", {}))
            s.set(u, Ht - 3, v - 1, m["light"], **m.get("light_p", {}))
    cu = u0 + W // 2
    for v in range(v0 + 6, v0 + D - 4, 8):
        s.fill(cu, Ht - 2, v, cu, Ht, v, "chain", axis="y")
        s.set(cu, Ht - 3, v, m["chand"])
        for du, dv, f in ((1, 0, "east"), (-1, 0, "west"), (0, 1, "south"), (0, -1, "north")):
            s.set(cu + du, Ht - 3, v + dv, "end_rod", facing=f)
        s.set(cu, Ht - 4, v, "end_rod", facing="down")
    for v in range(v0 + 5, v0 + D - 1):
        for du in (-1, 0, 1):
            s.set(cu + du, 1, v, m["carpet"])
    s.fill(cu - 4, 1, v0 + 1, cu + 4, 1, v0 + 3, m["dais"])
    s.fill(cu - 2, 2, v0 + 1, cu + 2, 2, v0 + 2, m["dais"])
    s.set(cu, 3, v0 + 1, m["throne"], **ST("north"))
    s.set(cu - 1, 3, v0 + 1, m["throne"], **ST("east")); s.set(cu + 1, 3, v0 + 1, m["throne"], **ST("west"))
    s.fill(cu, 4, v0 + 1, cu, 6, v0 + 1, m["pillar"], **({"axis": "y"} if "pillar" in m["pillar"] or "log" in m["pillar"] else {}))
    for k in (-4, 4):
        s.set(cu + k, 2, v0 + 1, "lantern", **STAND)
    for u in (u0 + 2, u0 + W - 3):
        S_chest(s, u, 1, v0 + 1, "south", m["loot"])
        S_chest(s, u, 1, v0 + 2, "south", m["loot"])
    s.fill(cu - 1, 1, v0 + D - 1, cu + 1, 4, v0 + D - 1, "air")
    for v in range(v0 + 3, v0 + D - 3, 6):
        for u in (u0, u0 + W - 1):
            s.fill(u, Ht - 5, v, u, Ht - 2, v, m["window"])
    return cu


def cyl(w, cx, cz, r, y1, y2, block, hollow=False):
    for dx in range(-r - 1, r + 2):
        for dz in range(-r - 1, r + 2):
            d = math.hypot(dx, dz)
            if d <= r + 0.4 and (not hollow or d > r - 1.1):
                w.fill(cx + dx, y1, cz + dz, cx + dx, y2, cz + dz, block)


def cone(w, cx, cz, r, y, block, tip):
    k = 0
    while r - k * 0.7 > 0.2:
        rr = r - k * 0.7
        for dx in range(-r - 1, r + 2):
            for dz in range(-r - 1, r + 2):
                if math.hypot(dx, dz) <= rr + 0.3:
                    w.set(cx + dx, y + k, cz + dz, block)
        k += 1
    w.fill(cx, y + k, cz, cx, y + k + 2, cz, tip)
    return y + k + 3


def stripes(w, cx, cz, r, y1, y2, a, b):
    for dx in range(-r - 1, r + 2):
        for dz in range(-r - 1, r + 2):
            d = math.hypot(dx, dz)
            if r - 1.1 < d <= r + 0.4:
                ang = int((math.degrees(math.atan2(dz, dx)) % 360) / 30)
                for y in range(y1, y2 + 1):
                    w.set(cx + dx, y, cz + dz, B(a if (y + ang) % 4 < 2 else b))


CANDY = dict(court="white_concrete", wall="mud_bricks", trim="white_concrete", crenel="white_concrete",
             tower=("red_concrete", "white_concrete"), roof="pink_concrete", spire="gold_block",
             gate_post=("red_concrete", "white_concrete"))
SNOWF = dict(court="snow_block", wall="snow_block", trim="packed_ice", crenel="blue_ice",
             tower=("packed_ice", "snow_block"), roof="blue_ice", spire="sea_lantern",
             gate_post=("blue_ice", "packed_ice"))


def castle(w, name, m, rng, keep):
    cx, cz, gy, _ = SITES[name]
    face = facing_to(-cx, -cz)
    N = 41
    s = S(w, cx, gy, cz, R_OF[face], N, N)
    s.fill(-8, 1, -8, N + 7, 34, N + 16, "air")
    s.fill(-8, -6, -8, N + 7, 0, N + 16, "snow_block")
    s.fill(0, 0, 0, N - 1, 0, N - 1, m["court"], clear=True)
    for u in range(N):
        for v in range(N):
            e = min(u, v, N - 1 - u, N - 1 - v)
            if e <= 1:
                s.fill(u, -6, v, u, 10, v, m["wall"])
                s.set(u, 10, v, m["trim"])
                if e == 0 and (u + v) % 2 == 0:
                    s.set(u, 11, v, m["crenel"])
                if e == 0 and rng.random() < 0.3:
                    s.fill(u, 9 - int(rng.integers(1, 3)), v, u, 9, v, m["trim"])
            elif e == 2:
                s.set(u, 9, v, m["wall"])
    for (u, v) in ((3, 3), (N - 4, 3), (3, N - 4), (N - 4, N - 4)):
        x, z = s.pos(u, v)
        cyl(w, x, z, 5, gy - 6, gy + 18, B(m["wall"]))
        stripes(w, x, z, 5, gy + 1, gy + 18, *m["tower"])
        cyl(w, x, z, 4, gy + 1, gy + 18, AIR)
        cyl(w, x, z, 4, gy + 12, gy + 12, B(m["court"]))
        cyl(w, x, z, 6, gy + 19, gy + 19, B(m["trim"]))
        cone(w, x, z, 6, gy + 20, B(m["roof"]), B(m["spire"]))
        for k in range(0, 360, 90):
            w.set(x + round(5 * math.cos(math.radians(k))), gy + 15, z + round(5 * math.sin(math.radians(k))), B("glass"))
    s.fill(17, 1, N - 2, 23, 7, N - 1, "air")
    s.fill(16, 8, N - 1, 24, 8, N - 1, m["trim"])
    for u in (14, 26):
        x, z = s.pos(u, N + 2)
        stripes(w, x, z, 1, gy + 1, gy + 9, *m["gate_post"])
        cyl(w, x, z, 1, gy + 10, gy + 10, B(m["spire"]))
    for v in range(N, N + 14):
        for u in range(18, 23):
            s.set(u, 0, v, m["court"], clear=True)
        if v % 3 == 0:
            for u in (16, 24):
                s.set(u, 1, v, ["red_stained_glass", "lime_stained_glass", "orange_stained_glass", "purple_stained_glass"][v % 4])
    POI.setdefault("lochy", {})[name] = list(s.pos(20, 20)) + [gy]
    cam, tgt = s.pos(34, N + 40), s.pos(20, 18)
    POI.setdefault("ujecia", []).append([f"4x_{name}_zewnatrz", [cam[0], gy + 30, cam[1]], [tgt[0], gy + 8, tgt[1]], "dzien"])
    return s


def gingerbread(w, rng):
    s = castle(w, "piernik", CANDY, rng, True)
    m = dict(wall="mud_bricks", floor=("white_concrete", "pink_concrete"), pillar="red_concrete", light="lantern",
             light_p=HANG, chand="glowstone", carpet="red_carpet", dais="white_concrete", throne="mud_brick_stairs",
             loot="minecraft:chests/village/village_weaponsmith", window="orange_stained_glass")
    cu = boss_hall(s, 9, 6, 23, 22, 10, m, rng)
    s.fill(8, 11, 5, 32, 11, 28, "white_concrete")
    for k in range(1, 5):
        s.fill(8 + k, 11 + k, 5 + k, 32 - k, 11 + k, 28 - k, "white_concrete" if k % 2 else "pink_concrete")
    for v in range(8, 26, 4):
        s.set(10, 1, v, "cake", bites=0); s.set(30, 1, v, "cake", bites=0)
    for u in range(4, 37, 3):                                  # bezy na dziedzincu
        s.set(u, 1, 36, ["lime_stained_glass", "red_stained_glass", "yellow_stained_glass"][u % 3])
    cam, tgt = s.pos(cu + 3, 22), s.pos(cu, 7)
    POI["ujecia"].append(["4y_piernik_sala", [cam[0], s.y + 5, cam[1]], [tgt[0], s.y + 3, tgt[1]], "dzien"])


def snow_fortress(w, rng):
    s = castle(w, "balwan", SNOWF, rng, False)
    cu = 20
    for k in range(0, 360, 30):
        x, z = s.pos(cu + round(13 * math.cos(math.radians(k))), 20 + round(13 * math.sin(math.radians(k))))
        if k % 60 == 0:
            w.fill(x, s.y + 1, z, x, s.y + 7, z, B("packed_ice")); w.set(x, s.y + 8, z, B("sea_lantern"))
        else:
            snowman(w, x, s.y, z, facing_to(*(np.subtract(s.pos(cu, 20), (x, z)))))
    cx, cz = s.pos(cu, 20)
    cyl(w, cx, cz, 5, s.y + 1, s.y + 1, B("blue_ice"))
    cyl(w, cx, cz, 3, s.y + 2, s.y + 2, B("packed_ice"))
    w.set(cx, s.y + 3, cz, B("lodestone"))
    for u in (5, 35):
        S_chest(s, u, 1, 6, "south", "minecraft:chests/igloo_chest")
    cam, tgt = s.pos(28, 30), s.pos(20, 18)
    POI["ujecia"].append(["4y_balwan_dziedziniec", [cam[0], s.y + 9, cam[1]], [tgt[0], s.y + 2, tgt[1]], "dzien"])


def witch_tower(w, rng):
    cx, cz, gy, _ = SITES["wiedzma"]
    R, Ht = 7, 46
    face = facing_to(-cx, -cz)
    cyl(w, cx, cz, 17, gy + 1, gy + 50, AIR)
    for dx in range(-17, 18):
        for dz in range(-17, 18):
            d = math.hypot(dx, dz)
            if d <= 16.4:
                w.set(cx + dx, gy, cz + dz, P("polished_tuff" if d < 9 or (dx + dz) % 3 else "tuff_bricks"))
            if 15.6 < d <= 16.4:
                gate = facing_to(dx, dz) == face and min(abs(dx), abs(dz)) <= 2
                if not gate:
                    w.fill(cx + dx, gy - 3, cz + dz, cx + dx, gy + 3, cz + dz, B("tuff_bricks"))
                    w.set(cx + dx, gy + 4, cz + dz, B("tuff_brick_wall"))
    cyl(w, cx, cz, R, gy - 6, gy + Ht, B("tuff_bricks"))
    for y in range(gy + 1, gy + Ht + 1):
        for dx in range(-R - 1, R + 2):
            for dz in range(-R - 1, R + 2):
                d = math.hypot(dx, dz)
                if R - 1.1 < d <= R + 0.4:
                    ang = math.degrees(math.atan2(dz, dx)) % 360
                    if (y - gy) % 8 == 0:
                        w.set(cx + dx, y, cz + dz, B("packed_ice"))
                    elif (y - gy) % 8 in (4, 5, 6) and int(ang) % 45 < 9:
                        w.set(cx + dx, y, cz + dz, B("light_blue_stained_glass"))
                    elif (y - gy) % 8 == 7:
                        w.set(cx + dx, y, cz + dz, B("polished_tuff"))
    cyl(w, cx, cz, R - 1, gy + 1, gy + Ht, AIR)
    cyl(w, cx, cz, R - 1, gy, gy, B("polished_tuff"))
    steps = []
    for t in range(0, 40):
        a = math.radians(t * 14)
        tx, tz = -math.sin(a), math.cos(a)
        for rr in (4.6, 5.6):
            px, pz = cx + round(rr * math.cos(a)), cz + round(rr * math.sin(a))
            w.set(px, gy + 1 + t, pz, B("tuff_brick_stairs", **ST(facing_to(tx, tz))))
            steps.append((px, pz))
    for k in range(1, 6):
        y = gy + 8 * k
        for dx in range(-4, 5):
            for dz in range(-4, 5):
                if math.hypot(dx, dz) <= (4.2 if k < 5 else 6.2) and (cx + dx, cz + dz) not in steps[-4:]:
                    w.set(cx + dx, y, cz + dz, B("spruce_planks" if k < 5 else "polished_tuff"))
        w.set(cx, y - 1, cz, B("soul_lantern", **HANG))
    floors = {1: "bookshelf", 2: "water_cauldron", 3: "amethyst_cluster", 4: "iron_bars"}
    for k, item in floors.items():
        y = gy + 8 * k + 1
        for a in range(0, 360, 40):
            px, pz = cx + round(3 * math.cos(math.radians(a))), cz + round(3 * math.sin(math.radians(a)))
            if item == "water_cauldron":
                w.set(px, y, pz, B(item, level=3) if a % 80 else B("brewing_stand", has_bottle_0=T, has_bottle_1=F, has_bottle_2=T))
            elif item == "amethyst_cluster":
                w.set(px, y, pz, B(item, facing="up", waterlogged=F))
            elif item == "iron_bars":
                w.fill(px, y, pz, px, y + 2, pz, B(item))
            else:
                w.fill(px, y, pz, px, y + 1, pz, B(item))
        if k == 1:
            w.set(cx, y, cz, B("enchanting_table"))
        if k == 4:
            chest_w(w, cx, y, cz, "south", "minecraft:chests/stronghold_library")
    top = gy + 41
    for a in range(0, 360, 30):
        px, pz = cx + round(5 * math.cos(math.radians(a))), cz + round(5 * math.sin(math.radians(a)))
        w.set(px, top, pz, B("purple_candle", candles=4, lit=T, waterlogged=F))
    w.set(cx, top, cz, B("lodestone")); w.set(cx, top + 1, cz, B("purple_candle", candles=4, lit=T, waterlogged=F))
    cyl(w, cx, cz, R + 1, gy + Ht + 1, gy + Ht + 1, B("polished_tuff"))
    cone(w, cx, cz, R + 1, gy + Ht + 2, B("deepslate_tiles"), B("blue_ice"))
    for k in range(0, 360, 90):
        px, pz = cx + round((R - 1) * math.cos(math.radians(k))), cz + round((R - 1) * math.sin(math.radians(k)))
        w.set(px, gy + Ht - 1, pz, B("soul_lantern", **HANG))
    dx, dz = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[face]
    for k in (-1, 0, 1):
        px, pz = cx + dx * R + dz * k, cz + dz * R + dx * k
        w.fill(px, gy + 1, pz, px, gy + 4, pz, AIR)
    POI.setdefault("lochy", {})["wiedzma"] = [cx, cz, top]
    POI.setdefault("ujecia", []).append(["4x_wiedzma_zewnatrz", [cx + dx * 45 + dz * 20, gy + 32, cz + dz * 45 + dx * 20], [cx, gy + 26, cz], "zachod"])
    POI["ujecia"].append(["4y_wiedzma_szczyt", [cx + 3, top + 3, cz + 3], [cx - 3, top, cz - 3], "noc"])


DARK = dict(wall="deepslate_bricks", floor=("deepslate_tiles", "polished_blackstone"), pillar="polished_blackstone_bricks",
            light="soul_lantern", light_p=HANG, chand="shroomlight", carpet="red_carpet", dais="polished_blackstone",
            throne="blackstone_stairs", loot="minecraft:chests/ancient_city", window="iron_bars")


def krampus_crypt(w, rng):
    cx, cz, gy, _ = SITES["krampus"]
    face = facing_to(-cx, -cz)
    s = S(w, cx, gy, cz, R_OF[face], 25, 29)
    s.fill(-6, 1, -6, 31, 18, 40, "air")
    d = S(w, cx, gy - 15, cz, R_OF[face], 25, 29)
    cu = boss_hall(d, 0, 0, 25, 29, 9, DARK, rng)
    for u in range(1, 24):
        for v in range(1, 28):
            if rng.random() < 0.08:
                d.set(u, 0, v, "sculk")
    for u, v in ((6, 8), (18, 8), (6, 20), (18, 20)):
        d.fill(u, 1, v, u, 3, v, "iron_bars"); d.set(u, 4, v, "polished_blackstone_bricks")
        d.set(u, 1, v + 2, "soul_campfire", **CAMP)
    # ruiny kaplicy
    for u in range(4, 21):
        for v in range(6, 27):
            edge = u in (4, 20) or v in (6, 26)
            s.set(u, 0, v, "deepslate_tiles" if rng.random() < 0.8 else "cobbled_deepslate")
            if edge:
                hgt = int(4 + 5 * abs(math.sin(u * 0.7 + v * 0.3))) if rng.random() < 0.85 else 0
                for y in range(1, hgt + 1):
                    s.set(u, y, v, "cracked_deepslate_bricks" if rng.random() < 0.3 else "deepslate_bricks")
                if v in (6, 26) and u % 4 == 0 or u in (4, 20) and v % 4 == 0:
                    s.fill(u, 3, v, u, 5, v, "iron_bars")
    s.fill(11, 1, 26, 13, 5, 26, "air")
    for v in range(8, 25, 4):
        s.fill(6, 6, v, 18, 6, v, "dark_oak_log", axis="x")
    for i in range(0, 15):                                      # schody do krypty
        v = 22 - i
        s.fill(11, -i - 1, v, 13, 3, v, "air")
        s.fill(11, -i - 1, v, 13, -i - 1, v, "deepslate_brick_stairs", **ST("south"))
        s.fill(10, -i - 1, v, 10, 2 - i, v, "deepslate_bricks"); s.fill(14, -i - 1, v, 14, 2 - i, v, "deepslate_bricks")
        if i % 4 == 2:
            s.set(10, 1 - i, v, "soul_lantern", **STAND)
    for u in range(-2, 27, 3):                                  # cmentarz
        for v in (30, 33, 36):
            if rng.random() < 0.7:
                s.set(u, 1, v, "deepslate_brick_wall"); s.set(u, 2, v, "chiseled_deepslate" if rng.random() < 0.5 else "deepslate_brick_wall")
                s.set(u, 1, v + 1, "coarse_dirt")
    for k in range(6):
        x, z = s.pos(int(rng.integers(-5, 30)), int(rng.integers(-5, 40)))
        gy2 = s.y
        if w.get(x, gy2 + 1, z) == AIR:
            w.fill(x, gy2 + 1, z, x, gy2 + 6, z, B("dark_oak_log", axis="y"))
            for b in range(3):
                bx, bz = rng.choice([-1, 1]), rng.choice([-1, 1])
                w.set(x + bx, gy2 + 4 + b, z, B("dark_oak_log", axis="x")); w.set(x, gy2 + 5 + b, z + bz, B("dark_oak_log", axis="z"))
    for u, v in ((2, 28), (22, 28), (2, 4), (22, 4)):
        s.set(u, 1, v, "deepslate_brick_wall"); s.set(u, 2, v, "soul_lantern", **STAND)
    POI.setdefault("lochy", {})["krampus"] = list(d.pos(cu, 4)) + [d.y + 1]
    cam, tgt = s.pos(30, 46), s.pos(12, 14)
    POI.setdefault("ujecia", []).append(["4x_krampus_zewnatrz", [cam[0], gy + 18, cam[1]], [tgt[0], gy + 3, tgt[1]], "zachod"])
    cam, tgt = d.pos(cu + 4, 25), d.pos(cu, 2)
    POI["ujecia"].append(["4y_krampus_krypta", [cam[0], d.y + 6, cam[1]], [tgt[0], d.y + 3, tgt[1]], "noc"])


ICE = dict(wall="calcite", floor=("smooth_quartz", "polished_diorite"), pillar="quartz_pillar", light="sea_lantern",
           chand="sea_lantern", carpet="blue_carpet", dais="smooth_quartz", throne="quartz_stairs",
           loot="minecraft:chests/end_city_treasure", window="light_blue_stained_glass")


def nutcracker(w, x, y, z):
    for dx in (-1, 1):
        w.fill(x + dx, y + 1, z, x + dx, y + 3, z, B("black_concrete"))
    w.fill(x - 1, y + 4, z, x + 1, y + 7, z, B("red_concrete"))
    w.fill(x - 1, y + 5, z, x + 1, y + 5, z, B("gold_block"))
    for dx in (-2, 2):
        w.fill(x + dx, y + 5, z, x + dx, y + 7, z, B("red_concrete"))
    w.fill(x - 1, y + 8, z, x + 1, y + 9, z, B("smooth_sandstone"))
    w.set(x, y + 8, z, B("white_concrete"))
    w.fill(x - 1, y + 10, z, x + 1, y + 12, z, B("black_concrete"))
    w.set(x, y + 13, z, B("gold_block"))


def palace(w, rng):
    cx, cz, gy, _ = SITES["palac"]
    face = facing_to(-cx, -cz)
    s = S(w, cx, gy, cz, R_OF[face], 61, 41)
    s.fill(-6, 1, -6, 66, 44, 56, "air")
    s.fill(-6, -6, -6, 66, 0, 56, "snow_block")
    s.fill(0, -6, 0, 60, 2, 40, "calcite")
    s.fill(0, 2, 0, 60, 2, 40, "smooth_quartz", clear=True)
    for k, y in ((41, 1), (42, 0), (43, -1)):
        s.fill(22, y + 1, k, 38, y + 1, k, "quartz_stairs", **ST("north"))
    h = S(w, cx, gy + 2, cz, R_OF[face], 61, 41)
    cu = boss_hall(h, 6, 4, 49, 27, 15, ICE, rng)
    for u in range(6, 55, 4):
        for v in (4, 30):
            h.fill(u, 1, v, u, 15, v, "quartz_pillar", axis="y")
    for v in range(4, 31, 4):
        for u in (6, 54):
            h.fill(u, 1, v, u, 15, v, "quartz_pillar", axis="y")
    for u in range(6, 55):
        for v in (4, 30):
            h.set(u, 16, v, "gold_block" if u % 8 == 2 else "smooth_quartz")
            h.set(u, 17, v, "smooth_quartz_slab", type="bottom", waterlogged=F) if u % 2 else None
    for u in range(8, 54, 4):
        for v in (4, 30):
            h.fill(u + 1, 5, v, u + 2, 12, v, "light_blue_stained_glass")
    for (u, v, r) in ((30, 17, 10), (12, 17, 5), (48, 17, 5)):
        x, z = h.pos(u, v)
        yb = h.y + 16
        for dx in range(-r, r + 1):
            for dy in range(0, r + 1):
                for dz in range(-r, r + 1):
                    dd = math.sqrt(dx * dx + dy * dy + dz * dz)
                    if r - 1 < dd <= r:
                        rib = (dx == 0 or dz == 0 or abs(dx) == abs(dz))
                        w.set(x + dx, yb + dy, z + dz, B("gold_block" if rib and r > 6 else "blue_ice" if (dy + dx) % 3 else "packed_ice"))
        w.fill(x, yb + r + 1, z, x, yb + r + 4, z, B("gold_block"))
        w.set(x, yb + r + 5, z, B("sea_lantern"))
    for (u, v) in ((3, 2), (57, 2), (3, 32), (57, 32)):
        x, z = h.pos(u, v)
        cyl(w, x, z, 3, h.y - 2, h.y + 22, B("calcite"))
        for y in range(h.y + 4, h.y + 22, 6):
            cyl(w, x, z, 3, y, y, B("smooth_quartz"))
        cone(w, x, z, 4, h.y + 23, B("blue_ice"), B("gold_block"))
    for u in (18, 42):
        x, z = s.pos(u, 44)
        nutcracker(w, x, gy - 1, z)
    for v in range(46, 70, 6):
        for u in (22, 38):
            x, z = s.pos(u, v)
            g = w.get(x, gy, z)
            lamppost(w, x, gy, z, 4, "sea_lantern" if False else "lantern")
    POI.setdefault("lochy", {})["palac"] = list(h.pos(cu, 6)) + [h.y + 1]
    cam, tgt = s.pos(30, 95), s.pos(30, 20)
    POI.setdefault("ujecia", []).append(["4x_palac_zewnatrz", [cam[0], gy + 30, cam[1]], [tgt[0], gy + 14, tgt[1]], "zachod"])
    cam, tgt = h.pos(cu + 6, 28), h.pos(cu, 6)
    POI["ujecia"].append(["4y_palac_sala", [cam[0], h.y + 9, cam[1]], [tgt[0], h.y + 4, tgt[1]], "noc"])


def blob(w, cx, cy, cz, rx, ry, rz, floor_y, inner_floor, shell, rng):
    for dx in range(-rx - 3, rx + 4):
        for dy in range(-ry - 3, ry + 4):
            for dz in range(-rz - 3, rz + 4):
                d = (dx / rx) ** 2 + (dy / ry) ** 2 + (dz / rz) ** 2
                x, y, z = cx + dx, cy + dy, cz + dz
                if d < 1:
                    if y > floor_y:
                        w.set(x, y, z, AIR)
                    elif y == floor_y:
                        w.set(x, y, z, B(inner_floor[rng.integers(len(inner_floor))]))
                elif d < 1.35 and w.get(x, y, z) != AIR:
                    w.set(x, y, z, B(shell[rng.integers(len(shell))]))


def yeti_cave(w, h, rng):
    cz = -320
    x = 0
    while x < 220 and ground(h, x, cz) > 100:
        x += 1
    ey = ground(h, x, cz)
    hx = x - 46
    blob(w, hx, ey + 9, cz, 26, 13, 21, ey, ["packed_ice", "blue_ice", "snow_block", "packed_ice"],
         ["packed_ice", "blue_ice", "calcite", "stone", "packed_ice", "snow_block"], rng)
    for dz in range(-2, 3):
        for xx in range(hx + 20, x + 4):
            w.set(xx, ey, cz + dz, B("packed_ice"))
            w.fill(xx, ey + 1, cz + dz, xx, ey + 5, cz + dz, AIR)
            if abs(dz) == 2 or True:
                w.set(xx, ey + 6, cz + dz, B("blue_ice" if (xx + dz) % 3 else "packed_ice"))
        for xx in range(hx + 20, x + 4):
            for side in (-3, 3):
                w.fill(xx, ey, cz + side, xx, ey + 5, cz + side, B("packed_ice" if xx % 4 else "blue_ice"))
            if xx % 6 == 0:
                w.set(xx, ey + 4, cz + 2, B("soul_lantern", **HANG))
    for dz in range(-5, 6):                                     # brama
        for y in range(ey, ey + 10):
            if abs(dz) >= 3 or y >= ey + 7:
                w.set(x + 3, y, cz + dz, B("blue_ice" if (y + dz) % 2 else "packed_ice"))
    w.set(x + 3, ey + 8, cz, B("sea_lantern"))
    for dz in (-7, 7):
        snowman(w, x + 6, ey, cz + dz, "east")
    for k in range(10):                                         # kolumny i sople
        a = math.radians(k * 36)
        px, pz = hx + round(17 * math.cos(a)), cz + round(14 * math.sin(a))
        w.fill(px, ey + 1, pz, px, ey + 24, pz, B("packed_ice"))
    for _ in range(140):
        px, pz = hx + int(rng.integers(-24, 25)), cz + int(rng.integers(-19, 20))
        for y in range(ey + 22, ey + 8, -1):
            if w.get(px, y + 1, pz) != AIR and w.get(px, y, pz) == AIR:
                w.fill(px, y - int(rng.integers(0, 4)), pz, px, y, pz, B("packed_ice"))
                break
    cyl(w, hx, cz, 6, ey + 1, ey + 1, B("calcite"))
    cyl(w, hx, cz, 4, ey + 1, ey + 1, B("blue_ice"))
    w.set(hx, ey + 2, cz, B("lodestone"))
    for _ in range(20):
        px, pz = hx + int(rng.integers(-15, 16)), cz + int(rng.integers(-12, 13))
        w.set(px, ey + 1, pz, B("bone_block", axis=str(rng.choice(["x", "z", "y"]))))
    chest_w(w, hx - 20, ey + 1, cz, "east", "minecraft:chests/igloo_chest")
    chest_w(w, hx - 20, ey + 1, cz + 2, "east", "minecraft:chests/simple_dungeon")
    for k in range(0, 360, 45):
        px, pz = hx + round(8 * math.cos(math.radians(k))), cz + round(8 * math.sin(math.radians(k)))
        w.set(px, ey + 1, pz, B("sea_lantern"))
    POI.setdefault("lochy", {})["yeti"] = [hx, cz, ey + 1]
    POI.setdefault("ujecia", []).append(["4x_yeti_wejscie", [x + 30, ey + 10, cz + 18], [x, ey + 5, cz], "dzien"])
    POI["ujecia"].append(["4y_yeti_jaskinia", [hx + 18, ey + 8, cz + 10], [hx, ey + 3, cz], "dzien"])


def kraken_dome(w, rng):
    cx, cz, cy, R = 170, 70, 48, 12
    for dx in range(-R - 1, R + 2):
        for dy in range(-R - 1, R + 2):
            for dz in range(-R - 1, R + 2):
                d = math.sqrt(dx * dx + dy * dy + dz * dz)
                x, y, z = cx + dx, cy + dy, cz + dz
                if d <= R - 1 and dy > -5:
                    w.set(x, y, z, AIR)
                elif d <= R - 1 and dy == -5:
                    w.set(x, y, z, B("prismarine_bricks" if (dx + dz) % 2 else "dark_prismarine"))
                elif R - 1 < d <= R:
                    w.set(x, y, z, B("glass") if dy > 1 else B("sea_lantern") if dy == 1 and (dx + dz) % 3 == 0
                          else B("prismarine_bricks" if (dx * dz) % 2 else "dark_prismarine"))
    cyl(w, cx, cz, 4, cy - 5, cy - 5, B("water"))
    cyl(w, cx, cz, 4, cy - 8, cy - 6, B("water"))
    for k in range(0, 360, 30):
        w.set(cx + round(5 * math.cos(math.radians(k))), cy - 5, cz + round(5 * math.sin(math.radians(k))), B("sea_lantern"))
    tx = cx - 22                                                # szyb z powierzchni
    for y in range(cy - 5, SEA + 5):
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                edge = abs(dx) == 2 or abs(dz) == 2
                w.set(tx + dx, y, cz + dz, B("glass" if edge and y < SEA else "prismarine_bricks" if edge else "air"))
        w.set(tx, y, cz - 1, B("ladder", facing="south", waterlogged=F))
        w.set(tx, y, cz - 2, B("prismarine_bricks"))
    for xx in range(tx, cx - R + 2):                            # korytarz do kopuly
        for dz in range(-2, 3):
            for y in range(cy - 5, cy):
                edge = abs(dz) == 2 or y in (cy - 5, cy - 1)
                w.set(xx, y, cz + dz, B("glass" if edge and y == cy - 1 else "prismarine_bricks" if edge else "air"))
    w.fill(tx - 3, SEA + 1, cz - 3, tx + 3, SEA + 1, cz + 3, B("packed_ice"))
    for dx, dz in ((-3, -3), (3, -3), (-3, 3), (3, 3)):
        w.fill(tx + dx, SEA + 2, cz + dz, tx + dx, SEA + 5, cz + dz, B("prismarine_wall"))
    w.fill(tx - 3, SEA + 6, cz - 3, tx + 3, SEA + 6, cz + 3, B("dark_prismarine_slab", type="bottom", waterlogged=F))
    w.set(tx, SEA + 5, cz, B("sea_lantern"))
    w.fill(tx, SEA + 1, cz - 1, tx, SEA + 4, cz - 1, B("ladder", facing="south", waterlogged=F))
    w.fill(tx - 1, SEA + 2, cz + 3, tx + 1, SEA + 4, cz + 3, AIR)
    chest_w(w, cx + 8, cy - 4, cz, "west", "minecraft:chests/underwater_ruin_big")
    chest_w(w, cx - 8, cy - 4, cz + 3, "east", "minecraft:chests/buried_treasure")
    POI.setdefault("lochy", {})["kraken"] = [cx, cz, cy - 4]
    POI.setdefault("ujecia", []).append(["4x_kraken_wejscie", [tx + 16, SEA + 10, cz + 18], [tx, SEA + 3, cz], "zachod"])
    POI["ujecia"].append(["4y_kraken_kopula", [cx - 7, cy + 1, cz - 7], [cx + 2, cy - 3, cz + 2], "dzien"])


# ------------------------------------------------------------------ fabryka
def factory(w, rng):
    cx, cz, y = 200, -168, 71
    W, D, Hh = 33, 19, 8
    s = S(w, cx, y, cz, 0, W, D)
    mid = D // 2
    s.fill(-3, 1, -3, W + 2, 30, D + 14, "air")
    s.fill(-1, -7, -1, W, 0, D, "cobbled_deepslate")
    s.fill(1, 0, 1, W - 2, 0, D - 2, "polished_andesite", clear=True)
    for yy in range(1, Hh):
        for u in range(W):
            for v in (0, D - 1):
                s.set(u, yy, v, "bricks")
        for v in range(D):
            for u in (0, W - 1):
                s.set(u, yy, v, "bricks")
    for u in range(0, W, 4):
        for v in (0, D - 1):
            s.fill(u, 1, v, u, Hh, v, "stripped_dark_oak_log", axis="y")
            if u + 2 < W:
                s.fill(u + 1, 3, v, u + 3, 6, v, "waxed_copper_grate")
    for v in range(0, D, 4):
        for u in (0, W - 1):
            s.fill(u, 1, v, u, Hh, v, "stripped_dark_oak_log", axis="y")
    s.fill(0, Hh, 0, W - 1, Hh, 0, "stripped_dark_oak_log", axis="x")
    s.fill(0, Hh, D - 1, W - 1, Hh, D - 1, "stripped_dark_oak_log", axis="x")
    s.fill(14, 1, D - 1, 18, 6, D - 1, "air")
    s.fill(13, 7, D - 1, 19, 7, D - 1, "chiseled_tuff_bricks")
    for v in range(-1, D + 1):
        dist = min(v + 1, D - v)
        yy = Hh + dist
        for u in range(-1, W + 1):
            rs, rb = roof_parts("copper", rng)
            if v == mid:
                s.set(u, yy, v, rb)
            else:
                s.set(u, yy, v, rs, **ST("north" if v > mid else "south"))
        if 0 <= v < D:
            for u in (0, W - 1):
                s.fill(u, Hh + 1, v, u, yy - 1, v, "bricks")
    for u in (0, W - 1):
        s.fill(u, Hh + 3, mid - 1, u, Hh + 5, mid + 1, "waxed_copper_grate")
    for cu in (5, 27):
        s.fill(cu - 1, 1, 2, cu + 1, 26, 4, "bricks")
        for yy in (12, 18, 24):
            s.fill(cu - 1, yy, 2, cu + 1, yy, 4, "deepslate_bricks")
        s.set(cu, 27, 3, "campfire", **dict(CAMP, signal_fire=T))
    for u in range(3, W - 3, 4):
        s.fill(u, Hh, 1, u, Hh, D - 2, "stripped_dark_oak_log", axis="z")
        s.set(u, Hh - 1, mid, "chain", axis="y"); s.set(u, Hh - 2, mid, "copper_bulb", **BULB)
    for u in range(3, W - 3, 2):
        s.set(u, 1, 4, "loom", facing="south"); s.set(u, 1, D - 6, "crafting_table")
        s.set(u, 1, mid, "smooth_stone_slab", type="bottom", waterlogged=F)
    for v in range(D + 1, D + 13):
        for u in range(-2, W + 2):
            s.set(u, 0, v, "polished_andesite" if (u // 3 + v // 3) % 2 else "stone_bricks", clear=True)
    for u in (2, 6, 26, 30):
        for v in (D + 3, D + 6):
            for k in range(3):
                px, pz = s.pos(u + k % 2, v + k // 2)
                present(w, px, y - 1, pz, rng, tall=k == 0)
    for u in (10, 22):
        s.fill(u, 1, D + 4, u + 2, 1, D + 5, "barrel", facing="up", open=F)
        s.fill(u, 2, D + 4, u + 1, 2, D + 4, "barrel", facing="up", open=F)
    for u in (12, 20):
        gx, gz = s.pos(u, D + 12)
        double_lamp(w, gx, y - 1, gz)


# ------------------------------------------------------------------ jezioro i reszta
def lake_side(w, h, rng):
    for k, x in enumerate(range(104, 126)):
        for dz in (-1, 0, 1):
            w.set(x, SEA + 1, 62 + dz, B("spruce_planks") if dz == 0 or x % 2 else B("spruce_slab", type="bottom", waterlogged=F))
        if k % 6 == 0:
            w.fill(x, SEA - 6, 60, x, SEA, 60, B("spruce_log", axis="y"))
            w.fill(x, SEA - 6, 64, x, SEA, 64, B("spruce_log", axis="y"))
            lamppost(w, x, SEA + 1, 60, 2); lamppost(w, x, SEA + 1, 64, 2)
    gy = ground(h, 100, 62)
    house(w, 96, gy + 1, 62, R_OF["east"], 7, 5, PALETTES[1], rng, path=0)
    for a in range(0, 360, 20):
        t = math.radians(a)
        px, pz = 170 + round(1.35 * 58 * math.cos(t)), 70 + round(58 * math.sin(t))
        g = ground(h, px, pz)
        if SEA <= g < SEA + 8:
            lamppost(w, px, g, pz, 2)


def paths_to_places(w, h, rng):
    routes = [((0, 69), (0, 160)), ((-30, 196), (-134, 200)), ((200, -145), (180, -80)), ((50, -40), (178, -150)),
              ((0, -84), tuple(POI["pawilony"][0])), ((25, 205), tuple(POI["pawilony"][1])),
              ((-69, 0), tuple(POI["pawilony"][2])), ((69, 0), tuple(POI["pawilony"][3]))]
    for name, (x, z, y, r) in SITES.items():
        dd = math.hypot(x, z)
        routes.append(((int(x / dd * 80), int(z / dd * 80)), (int(x - np.sign(x) * (r + 6) * 0.7), int(z - np.sign(z) * (r + 6) * 0.7))))
    for (x1, z1), (x2, z2) in routes:
        steps = max(abs(x2 - x1), abs(z2 - z1), 1)
        for i in range(steps + 1):
            x, z = round(x1 + (x2 - x1) * i / steps), round(z1 + (z2 - z1) * i / steps)
            for dx in range(-1, 2):
                for dz in range(-1, 2):
                    yy = ground(h, x + dx, z + dz)
                    if yy > SEA and w.get(x + dx, yy, z + dz) in (B("snow_block"), B("dirt"), B("stone")) and w.get(x + dx, yy + 1, z + dz) == AIR:
                        r = rng.random()
                        w.set(x + dx, yy, z + dz, P("dirt_path") if r < 0.6 else P("coarse_dirt") if r < 0.85 else P("gravel"))
            if i % 16 == 8:
                yy = ground(h, x + 2, z + 2)
                if yy > SEA and w.get(x + 2, yy + 1, z + 2) == AIR:
                    lamppost(w, x + 2, yy, z + 2, 2)


KEEP = [(0, -6, 90), (-170, 200, 40), (0, 190, 36), (200, -165, 44), (106, 62, 18)]


def nature(w, h, v, rng):
    snowb = B("snow_block")
    clumps = noise(rng, 70)
    for x, z in rng.integers(-HALF + 8, HALF - 8, (int(N * N * v["forest"]), 2)):
        x, z = int(x), int(z)
        if clumps[z + HALF, x + HALF] < -0.02 and rng.random() < 0.93:
            continue
        y = ground(h, x, z)
        if y <= SEA + 1 or y > 128 or w.get(x, y, z) != snowb or w.get(x, y + 1, z) != AIR:
            continue
        if any(math.hypot(x - a, z - b) < r for a, b, r in KEEP):
            continue
        if any(math.hypot(x - a, z - b) < r + 8 for a, b, _, r in SITES.values()):
            continue
        if any(math.hypot(x - a, z - b) < 20 for a, b in POI.get("pawilony", [])):
            continue
        if abs(x) < 5 or abs(z) < 5:
            continue
        big = rng.random() < 0.12
        spruce(w, x, y, z, int(rng.integers(11, 17) if big else rng.integers(6, 12)), rng, big=big)
    for _ in range(260):                                       # glazy
        x, z = (int(c) for c in rng.integers(-440, 440, 2))
        y = ground(h, x, z)
        if y <= SEA + 1 or any(math.hypot(x - a, z - b) < r for a, b, r in KEEP) or any(math.hypot(x - a, z - b) < r + 8 for a, b, _, r in SITES.values()):
            continue
        mat = ["cobblestone", "mossy_cobblestone", "tuff", "andesite", "calcite", "stone"]
        rr = rng.integers(1, 3)
        for dx in range(-rr, rr + 1):
            for dz in range(-rr, rr + 1):
                for dy in range(0, rr + 1):
                    if dx * dx + dz * dz + dy * dy * 2 <= rr * rr + rng.random():
                        w.set(x + dx, y + dy, z + dz, B(mat[rng.integers(len(mat))]))
    for _ in range(40):                                        # lodowe kolce pod gora
        x, z = int(rng.integers(-160, 160)), int(rng.integers(-420, -230))
        y = ground(h, x, z)
        if y <= SEA + 1 or y > 140:
            continue
        hh = int(rng.integers(5, 16))
        for k in range(hh):
            rr = 1 if k < hh * 0.4 else 0
            for dx in range(-rr, rr + 1):
                for dz in range(-rr, rr + 1):
                    if abs(dx) + abs(dz) <= rr:
                        w.set(x + dx, y + 1 + k, z + dz, B("packed_ice"))


def connect(w):
    """Polaczenia plotow, szyb i murkow."""
    names = [n.split(":")[1] for n, _ in PALETTE]
    nonfull = ("air", "stairs", "slab", "fence", "pane", "_wall", "door", "lantern", "candle", "chain", "carpet",
               "rail", "torch", "campfire", "_bed", "banner", "pot", "leaves", "ladder", "bars", "cake", "cauldron",
               "anvil", "bell", "end_rod", "rod", "grindstone", "water", "lava", "snow", "sapling", "loom", "stonecutter")
    full = np.array([not any(k in n for k in nonfull) or n in ("snow_block",) for n in names] + [False] * 4096)
    kind = {}
    for i, n in enumerate(names):
        if n.endswith("_fence"):
            kind[i] = "fence"
        elif n.endswith("glass_pane") or n == "iron_bars":
            kind[i] = "pane"
        elif n.endswith("_wall") and "banner" not in n:
            kind[i] = "wall"
        elif n.endswith("fence_gate"):
            kind[i] = "gate"
    ids = [i for i, k in kind.items() if k != "gate"]
    if not ids:
        return
    ys, zs, xs = np.nonzero(np.isin(w.a, ids))
    updates = []
    for y, z, x in zip(ys, zs, xs):
        b = int(w.a[y, z, x])
        name, _ = PALETTE[b]
        k = kind[b]
        props = {}
        for d, (dx, dz) in (("north", (0, -1)), ("south", (0, 1)), ("east", (1, 0)), ("west", (-1, 0))):
            nz, nx = z + dz, x + dx
            nb = int(w.a[y, nz, nx]) if 0 <= nz < N and 0 <= nx < N else 0
            nk = kind.get(nb)
            ok = bool(full[nb]) or nk == k or (k == "fence" and nk == "gate") or \
                (k in ("pane", "wall") and nk in ("pane", "wall"))
            props[d] = ("low" if ok else "none") if k == "wall" else (T if ok else F)
        if k == "wall":
            props["up"] = T
        props["waterlogged"] = F
        updates.append((y, z, x, B(name.split(":")[1], **props)))
    for y, z, x, nb in updates:
        w.a[y, z, x] = nb


def snow_cover(w, rng):
    names = [n.split(":")[1] for n, _ in PALETTE]
    bad = ("stairs", "slab", "fence", "pane", "_wall", "door", "lantern", "candle", "chain", "carpet", "rail", "torch",
           "campfire", "bed", "banner", "pot", "ladder", "cake", "bell", "rod", "water", "ice", "glass", "froglight",
           "lantern", "glowstone", "bulb", "shroomlight", "wool", "trapdoor", "snow", "air", "redstone", "grate",
           "leaves_x")
    ok = np.array([not any(k in n for k in bad) or n == "snow_block" for n in names] + [False] * 8192)
    for b in CLEAR:
        ok[b] = False
    ok[B("spruce_leaves", **LEAF)] = True
    filled = w.a != AIR
    top = H - 1 - np.argmax(filled[::-1], axis=0)
    blocks = np.take_along_axis(w.a, top[None], 0)[0]
    zz, xx = np.nonzero(ok[blocks] & (top < H - 1))
    layers = 1 + (noise(rng, 9) > 0.15).astype(int) + (noise(rng, 23) > 0.25).astype(int)
    lut = {n: B("snow", layers=n) for n in (1, 2, 3)}
    for n in (1, 2, 3):
        sel = layers[zz, xx] == n
        w.a[top[zz[sel], xx[sel]] + 1, zz[sel], xx[sel]] = lut[n]


# ------------------------------------------------------------------ zapis
class Byte(int): pass
class Long(int): pass


def nbt(out, value):
    if isinstance(value, Byte): out.write(struct.pack(">b", value))
    elif isinstance(value, Long): out.write(struct.pack(">q", value))
    elif isinstance(value, int): out.write(struct.pack(">i", value))
    elif isinstance(value, str):
        raw = value.encode(); out.write(struct.pack(">H", len(raw)) + raw)
    elif isinstance(value, np.ndarray):
        out.write(struct.pack(">i", len(value)) + value.astype(">i8").tobytes())
    elif isinstance(value, list):
        out.write(struct.pack(">bi", tag(value[0]) if value else 0, len(value)))
        for item in value: nbt(out, item)
    else:
        for k, item in value.items():
            out.write(struct.pack(">b", tag(item))); nbt(out, k); nbt(out, item)
        out.write(b"\0")


def tag(v):
    for kind, number in ((Byte, 1), (Long, 4), (int, 3), (str, 8), (np.ndarray, 12), (list, 9), (dict, 10)):
        if isinstance(v, kind): return number


def pack(indices, bits):
    per = 64 // bits
    padded = np.zeros(math.ceil(len(indices) / per) * per, np.uint64)
    padded[:len(indices)] = indices
    shifted = padded.reshape(-1, per) << (np.arange(per, dtype=np.uint64) * np.uint64(bits))
    return np.bitwise_or.reduce(shifted, axis=1).view(np.int64)


def be_id(name):
    n = name.split(":")[1]
    if n.endswith("_bed"): return "minecraft:bed"
    if n.endswith("_sign"): return "minecraft:sign"
    if n.endswith("banner"): return "minecraft:banner"
    for k in ("campfire", "decorated_pot", "barrel", "bell", "chest", "furnace", "smoker"):
        if n == k or n.endswith("_" + k):
            return "minecraft:" + k
    return None


def biomes_for(h2, lake2):
    names = np.full((4, 4), "snowy_plains", dtype=object)
    names[h2 > 90] = "grove"
    names[h2 > 112] = "frozen_peaks"
    names[h2 <= SEA + 2] = "snowy_beach"
    names[h2 < SEA - 3] = "frozen_ocean"
    names[lake2] = "frozen_river"
    return names


def chunk_nbt(w, h, lake, cx, cz, be_lut):
    ix, iz = cx * 16 + HALF, cz * 16 + HALF
    sample = (slice(iz + 2, iz + 16, 4), slice(ix + 2, ix + 16, 4))
    flat = ["minecraft:" + n for n in biomes_for(h[sample], lake[sample]).reshape(-1)]
    bpal = sorted(set(flat))
    biomes = {"palette": bpal}
    if len(bpal) > 1:
        biomes["data"] = pack(np.tile([bpal.index(n) for n in flat], 4), max(1, (len(bpal) - 1).bit_length()))
    sections, bes = [], []
    for s in range(H // 16):
        block = w.a[s * 16:s * 16 + 16, iz:iz + 16, ix:ix + 16]
        part = block.reshape(-1)
        used, inverse = np.unique(part, return_inverse=True)
        pal = []
        for b in used:
            name, props = PALETTE[b]
            entry = {"Name": name}
            if props: entry["Properties"] = props
            pal.append(entry)
        states = {"palette": pal}
        if len(used) > 1:
            states["data"] = pack(inverse, max(4, (len(used) - 1).bit_length()))
        sections.append({"Y": Byte(s + Y0 // 16), "block_states": states, "biomes": biomes})
        mask = be_lut[block] != ""
        for yy, zz, xx in zip(*np.nonzero(mask)):
            pos = (int(cx * 16 + xx), int(Y0 + s * 16 + yy), int(cz * 16 + zz))
            entry = {"id": str(be_lut[block[yy, zz, xx]]), "x": pos[0], "y": pos[1], "z": pos[2], "keepPacked": Byte(0)}
            entry.update(w.be.get(pos, {}))
            bes.append(entry)
    return {"DataVersion": 3955, "xPos": cx, "zPos": cz, "yPos": Y0 // 16, "Status": "minecraft:full",
            "LastUpdate": Long(0), "InhabitedTime": Long(0), "isLightOn": Byte(0),
            "sections": sections, "block_entities": bes}


def save(w, h, lake, out):
    os.makedirs(out + "/region", exist_ok=True)
    be_lut = np.array([be_id(n) or "" for n, _ in PALETTE] + [""], dtype=object)
    c = HALF // 16
    for rx in range(-c // 32, c // 32):
        for rz in range(-c // 32, c // 32):
            header, body, sector = bytearray(8192), bytearray(), 2
            for cz in range(rz * 32, rz * 32 + 32):
                for cx in range(rx * 32, rx * 32 + 32):
                    buf = io.BytesIO()
                    buf.write(b"\x0a\0\0"); nbt(buf, chunk_nbt(w, h, lake, cx, cz, be_lut))
                    data = zlib.compress(buf.getvalue(), 6)
                    blob = struct.pack(">iB", len(data) + 1, 2) + data
                    blob += b"\0" * (-len(blob) % 4096)
                    at = 4 * ((cx & 31) + (cz & 31) * 32)
                    header[at:at + 4] = struct.pack(">I", (sector << 8) | (len(blob) // 4096))
                    sector += len(blob) // 4096
                    body += blob
            with open(f"{out}/region/r.{rx}.{rz}.mca", "wb") as f:
                f.write(header + body)


def datapack(out):
    root = out + "/datapacks/snowsmp"
    os.makedirs(root + "/data/snowsmp/function", exist_ok=True)
    os.makedirs(root + "/data/minecraft/tags/function", exist_ok=True)
    json.dump({"pack": {"pack_format": 48, "description": "SnowSMP"}}, open(root + "/pack.mcmeta", "w"))
    json.dump({"values": ["snowsmp:load"]}, open(root + "/data/minecraft/tags/function/load.json", "w"))
    open(root + "/data/snowsmp/function/load.mcfunction", "w").write(
        "worldborder center 0 0\nworldborder set 1000\nsetworldspawn 0 71 12\ngamerule spawnRadius 4\n")


def preview(w, path_):
    colors = {"snow": (240, 244, 250), "snow_block": (232, 238, 246), "water": (40, 72, 120), "ice": (150, 195, 235),
              "spruce_leaves": (48, 88, 68), "stone": (130, 134, 142), "dirt_path": (150, 120, 80),
              "coarse_dirt": (120, 90, 65), "packed_mud": (140, 105, 80), "gravel": (135, 128, 125),
              "deepslate_tiles": (55, 55, 60), "deepslate_tile_stairs": (55, 55, 60), "tuff_bricks": (100, 104, 95),
              "polished_tuff": (110, 114, 105), "polished_andesite": (140, 145, 145), "stone_bricks": (115, 115, 120),
              "red_nether_bricks": (110, 20, 25), "rail": (80, 60, 40), "powered_rail": (190, 150, 40)}
    lut = []
    for n, _ in PALETTE:
        k = n.split(":")[1]
        c = colors.get(k)
        if c is None:
            c = (190, 120, 70) if "copper" in k else (120, 90, 60) if any(t in k for t in ("spruce", "oak", "planks")) \
                else (170, 60, 60) if any(t in k for t in ("red", "brick", "mangrove")) else (150, 150, 150)
        lut.append(c)
    lut = np.array(lut, float)
    filled = (w.a != AIR) & ~np.isin(w.a, [B("snow", layers=n) for n in (1, 2, 3)])
    top = H - 1 - np.argmax(filled[::-1], axis=0)
    img = lut[np.take_along_axis(w.a, top[None], 0)[0]]
    dy, dx = np.gradient(top.astype(float))
    img *= np.clip(1 + (dx + dy) * 0.07, 0.65, 1.2)[..., None]
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(path_)


exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "archi.py"), encoding="utf-8").read(), "archi.py", "exec"))


def main(name, out):
    v = VARIANTS[name]
    rng = np.random.default_rng(v["seed"])
    w = World()
    h, lake = terrain(v, rng)
    base(w, h, lake, rng)
    metro_tunnel(w)
    for sx, sz, sname, color in METRO:
        metro_station(w, h, sx, sz, sname, color)
    metro_rails(w)
    village(w, h, rng)
    market(w, rng)
    arena(w, rng)
    factory(w, rng)
    lake_side(w, h, rng)
    yeti_cave(w, h, rng)
    kraken_dome(w, rng)
    witch_tower(w, rng)
    krampus_crypt(w, rng)
    gingerbread(w, rng)
    snow_fortress(w, rng)
    palace(w, rng)
    paths_to_places(w, h, rng)
    nature(w, h, v, rng)
    connect(w)
    snow_cover(w, rng)
    save(w, h, lake, out)
    datapack(out)
    preview(w, out + "/podglad.png")
    POI["wysokosc"] = {f"{x},{z}": ground(h, x, z) for x in range(-500, 500, 4) for z in range(-500, 500, 4)}
    json.dump(POI, open(out + "/poi.json", "w"))
    json.dump(POI.get("lochy", {}), open(out + "/snowsmp_lochy.json", "w"))
    print("gotowe:", name, "blokow w palecie:", len(PALETTE))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
