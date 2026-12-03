"""Generator swiatow SnowSMP (Minecraft 1.21.1). Uzycie: python3 genworld.py alpy|fiordy|dolina KATALOG"""
import io, json, math, os, struct, sys, zlib
import numpy as np
from PIL import Image

N, H, Y0, SEA = 1024, 256, -64, 62
HALF = N // 2
VARIANTS = {
    # seed, promien, wysokosc gory, poszarpanie brzegu, wzgorza, gestosc lasu
    "alpy":   dict(seed=24, radius=440, peak=95, ragged=0.30, hills=14, forest=0.014),
    "fiordy": dict(seed=7,  radius=450, peak=70, ragged=0.75, hills=22, forest=0.012),
    "dolina": dict(seed=12, radius=435, peak=50, ragged=0.18, hills=8,  forest=0.024),
}

# ---------- bloki ----------
PALETTE, IDS = [], {}
def B(name, **props):
    key = (name, tuple(sorted(props.items())))
    if key not in IDS:
        IDS[key] = len(PALETTE)
        PALETTE.append(("minecraft:" + name, {k: str(v) for k, v in props.items()}))
    return IDS[key]
AIR = B("air")

class World:
    def __init__(self):
        self.a = np.zeros((H, N, N), np.uint8)   # [y, z, x]
    def set(self, x, y, z, b):
        if -HALF <= x < HALF and -HALF <= z < HALF and Y0 <= y < Y0 + H:
            self.a[y - Y0, z + HALF, x + HALF] = b
    def get(self, x, y, z):
        return self.a[y - Y0, z + HALF, x + HALF]
    def fill(self, x1, y1, z1, x2, y2, z2, b):
        self.a[y1 - Y0:y2 - Y0 + 1, z1 + HALF:z2 + HALF + 1, x1 + HALF:x2 + HALF + 1] = b

def noise(rng, scale):
    n = N // scale + 3
    im = Image.fromarray(rng.random((n, n)).astype(np.float32), mode="F")
    return np.array(im.resize((n * scale, n * scale), Image.BICUBIC))[:N, :N] - 0.5

def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)

# ---------- teren ----------
def terrain(v, rng):
    z, x = np.mgrid[-HALF:HALF, -HALF:HALF].astype(np.float32)
    shape = noise(rng, 160) + 0.4 * noise(rng, 55) + 0.15 * noise(rng, 18)
    d = np.hypot(x, z) / v["radius"]
    land = 1.0 - d + shape * v["ragged"]
    edge = smooth((np.maximum(np.abs(x), np.abs(z)) - 465) / 35)
    land = land * (1 - edge) - 0.3 * edge      # lad nie dochodzi do krawedzi mapy
    h = SEA - 14 + 20 * smooth((land + 0.12) / 0.2)
    h += smooth(land / 0.3) * (3 + v["hills"] * np.clip(noise(rng, 90) + 0.25, 0, 1) + 3 * noise(rng, 24))
    mount = np.exp(-(((x) ** 2) / (2 * 95 ** 2) + ((z + 300) ** 2) / (2 * 70 ** 2)))
    h += mount * v["peak"] * (1 + 0.5 * noise(rng, 40) + 0.2 * noise(rng, 12)) * smooth(land / 0.15)

    def flatten(cx, cz, r, level, blend=35):
        t = smooth((r + blend - np.hypot(x - cx, z - cz)) / blend)
        h[:] = h * (1 - t) + level * t
    flatten(0, 0, 75, 70)          # wioska
    flatten(-170, 200, 36, 69)     # arena
    flatten(0, 190, 40, 69)        # jarmark
    flatten(200, -170, 36, 70)     # fabryka
    for sx, sz in ((0, -250), (0, 250), (-270, 0), (270, 0)):
        flatten(sx, sz, 22, 70)
    lake = np.hypot((x - 170) / 1.35, z - 70) + 22 * noise(rng, 35)
    h = np.where(lake < 52, np.minimum(h, SEA - 4 + lake / 14), h)
    h = np.where((lake >= 52) & (lake < 70), np.minimum(h, SEA + 1 + (lake - 52) * 0.5), h)
    return np.rint(h).astype(np.int16), lake < 52

def base(w, h, lake, rng):
    ys = np.arange(H).reshape(-1, 1, 1) + Y0
    stone, dirt, snowb = B("stone"), B("dirt"), B("snow_block")
    a = w.a
    gy, gx = np.gradient(h.astype(float))
    steep = np.hypot(gx, gy) > 1.1
    for i in range(H):
        y = i + Y0
        layer = a[i]
        layer[y <= h] = stone
        layer[(y <= h) & (y > h - 4) & ~steep] = dirt
        layer[(y == h) & ~steep] = snowb
        layer[(y == h) & (h <= SEA + 1)] = B("gravel")
        layer[(y > h) & (y <= SEA)] = B("water")
        if y == SEA:
            frozen = (h < SEA) & (lake | (h > SEA - 8))
            layer[frozen] = B("ice")
        if y > 105:
            layer[(y == h) & (y % 7 < 2) & steep] = B("packed_ice")
    a[0] = B("bedrock")
    # rudy (brak jaskin, wiec troche gesciej)
    for name, count, top in (("coal_ore", 9000, 90), ("iron_ore", 7000, 64), ("copper_ore", 3000, 64),
                             ("gold_ore", 1400, 20), ("redstone_ore", 1600, 0), ("lapis_ore", 700, 20),
                             ("diamond_ore", 700, -10), ("zinc", 0, 0)):
        if not count:
            continue
        ore = B(name)
        for _ in range(count):
            x, y, z = rng.integers(2, N - 3), rng.integers(2, top - Y0), rng.integers(2, N - 3)
            blob = a[y:y + 2, z:z + 2, x:x + 2]
            blob[(blob == stone) & (rng.random(blob.shape) < 0.75)] = ore

# ---------- budowle ----------
def lamp(w, x, y, z):
    w.fill(x, y + 1, z, x, y + 3, z, B("spruce_log", axis="y"))
    w.set(x, y + 4, z, B("lantern", hanging="false"))

def tree(w, x, y, z, height, decorated=False, rng=None):
    leaf = B("spruce_leaves", persistent="true", distance=7)
    log = B("spruce_log", axis="y")
    for i in range(2, height + 1):
        r = max(0, int(round((height - i) * (0.42 if decorated else 0.3))))
        if i % 2 and r:
            r -= 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if dx * dx + dz * dz <= r * r + 1:
                    block = leaf
                    edge = dx * dx + dz * dz >= (r - 1) ** 2
                    if decorated and edge and rng.random() < 0.12:
                        block = B(str(rng.choice(["glowstone", "red_wool", "gold_block", "sea_lantern"])))
                    w.set(x + dx, y + i, z + dz, block)
    w.fill(x, y + 1, z, x, y + height - 1, z, log)
    w.set(x, y + height + 1, z, B("glowstone") if decorated else leaf)
    if not decorated:
        w.set(x, y + height + 2, z, B("snow", layers=1))

def house(w, cx, y, cz, hw, hd, wall="spruce_planks", roof="dark_oak", face="south"):
    """Dom na podlodze y, polszerokosc hw (x), polglebokosc hd (z), spadzisty dach wzdluz x."""
    post = B("stripped_spruce_log", axis="y")
    w.fill(cx - hw - 1, y + 1, cz - hd - 1, cx + hw + 1, y + 14, cz + hd + 1, AIR)
    w.fill(cx - hw, y - 3, cz - hd, cx + hw, y, cz + hd, B("stone_bricks"))
    w.fill(cx - hw + 1, y, cz - hd + 1, cx + hw - 1, y, cz + hd - 1, B("spruce_planks"))
    w.fill(cx - hw, y + 1, cz - hd, cx + hw, y + 4, cz + hd, B(wall))
    w.fill(cx - hw + 1, y + 1, cz - hd + 1, cx + hw - 1, y + 4, cz + hd - 1, AIR)
    for dx in (-hw, hw):
        for dz in (-hd, hd):
            w.fill(cx + dx, y + 1, cz + dz, cx + dx, y + 4, cz + dz, post)
    glass = B("glass")
    for dz in (-hd, hd):
        for dx in (-hw + 2, hw - 2):
            w.fill(cx + dx, y + 2, cz + dz, cx + dx, y + 3, cz + dz, glass)
    for dx in (-hw, hw):
        w.fill(cx + dx, y + 2, cz - 1, cx + dx, y + 3, cz + 1, glass)
    front = cz + hd if face == "south" else cz - hd
    out = 1 if face == "south" else -1
    inward = "north" if face == "south" else "south"
    for half, dy in (("lower", 1), ("upper", 2)):
        w.set(cx, y + dy, front, B("spruce_door", half=half, facing=inward, hinge="left", open="false"))
    w.set(cx - 1, y + 3, front + out, B("lantern", hanging="false"))
    w.set(cx - 1, y + 2, front + out, B("spruce_planks"))
    # dach
    for step in range(hd + 2):
        zz, yy = hd + 1 - step, y + 5 + step
        if zz == 0:
            w.fill(cx - hw - 1, yy, cz, cx + hw + 1, yy, cz, B(roof + "_planks"))
            w.fill(cx - hw - 1, yy + 1, cz, cx + hw + 1, yy + 1, cz, B("snow", layers=3))
            break
        for sign, facing in ((-1, "south"), (1, "north")):
            w.fill(cx - hw - 1, yy, cz + sign * zz, cx + hw + 1, yy, cz + sign * zz,
                   B(roof + "_stairs", facing=facing, half="bottom", shape="straight"))
        for dx in (-hw, hw):
            w.fill(cx + dx, yy, cz - zz + 1, cx + dx, yy, cz + zz - 1, B(wall))
    for xx in range(cx - hw - 1, cx + hw + 2, 2):     # lampki pod okapem
        w.set(xx, y + 4, front + out, B("lantern", hanging="true"))
    # komin i wnetrze
    w.fill(cx + hw - 2, y + 1, cz - hd + 1, cx + hw - 2, y + 7 + hd, cz - hd + 1, B("bricks"))
    w.set(cx - hw + 1, y + 1, cz, B("crafting_table"))
    w.set(cx - hw + 1, y + 1, cz + (1 if face == "north" else -1), B("furnace", facing="east", lit="false"))
    w.set(cx, y + 4, cz, B("glowstone"))

def disc(w, cx, y, cz, r, block, clear=12):
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            if dx * dx + dz * dz <= r * r:
                w.set(cx + dx, y, cz + dz, block)
                if clear:
                    w.fill(cx + dx, y + 1, cz + dz, cx + dx, y + clear, cz + dz, AIR)

def path(w, x1, z1, x2, z2):
    w.fill(x1, 70, z1, x2, 70, z2, B("packed_mud"))
    w.fill(x1, 71, z1, x2, 76, z2, AIR)

def village(w, rng):
    path(w, -2, -66, 2, 66)
    path(w, -66, -2, 66, 2)
    disc(w, 0, 70, 0, 18, B("stone_bricks"))
    tree(w, 0, 70, 0, 24, decorated=True, rng=rng)
    for dx, dz in ((-6, 5), (5, 6), (7, -4), (-5, -7), (3, 8), (-8, -1)):     # prezenty
        w.set(dx, 71, dz, B(str(rng.choice(["red_wool", "green_wool", "blue_wool", "yellow_wool"]))))
    for a in range(0, 360, 45):
        lamp(w, round(15 * math.cos(math.radians(a + 22))), 70, round(15 * math.sin(math.radians(a + 22))))
    walls = ["spruce_planks", "oak_planks", "bricks", "stripped_oak_log"]
    spots = [(-32, -18, "south"), (-50, -18, "south"), (24, -18, "south"), (46, -18, "south"),
             (-30, 18, "north"), (-50, 18, "north"), (26, 18, "north"), (48, 18, "north"),
             (-18, -42, "south"), (18, -42, "south"), (-18, 42, "north"), (18, 42, "north")]
    for i, (x, z, face) in enumerate(spots):
        wall = walls[i % len(walls)]
        if wall == "stripped_oak_log":
            wall = "stripped_birch_wood"
        house(w, x, 70, z, 5 + i % 2, 4, wall, "dark_oak" if i % 3 else "mangrove", face)
        end = z + (6 if face == "south" else -6)
        path(w, x, min(end, 0), x, max(end, 0)) if abs(z) < 30 else path(w, min(x, 0), end, max(x, 0), end)
    house(w, 0, 70, -60, 9, 6, "bricks", "mangrove", "south")                 # dom Mikolaja
    for z in range(-56, 57, 14):
        lamp(w, -4, 70, z) if abs(z) > 20 else None
        lamp(w, z, 70, 4) if abs(z) > 20 else None

def market(w, rng):
    disc(w, 0, 69, 190, 30, B("stone_bricks"))
    colors = ["red_wool", "green_wool", "white_wool"]
    for i, (dx, dz) in enumerate([(-18, -10), (0, -14), (18, -10), (-18, 10), (0, 14), (18, 10)]):
        x, z = dx, 190 + dz
        for px in (-3, 3):
            for pz in (-2, 2):
                w.fill(x + px, 70, z + pz, x + px, 72, z + pz, B("spruce_log", axis="y"))
        w.fill(x - 3, 70, z, x + 3, 70, z, B("barrel", facing="up", open="false"))
        for k in range(-4, 5):
            w.fill(x + k, 73, z - 3, x + k, 73, z + 3, B(colors[i % 3] if k % 2 else "white_wool"))
        w.set(x, 72, z, B("lantern", hanging="true"))
    tree(w, 0, 69, 190, 12, decorated=True, rng=rng)

def arena(w):
    cx, cz, y = -170, 200, 69
    disc(w, cx, y, cz, 34, B("stone_bricks"), 20)
    disc(w, cx, y, cz, 27, B("snow_block"), 0)
    for a in range(0, 3600, 3):
        t = math.radians(a / 10)
        deg = a / 10
        gate = min(abs(deg - g) for g in (0, 90, 180, 270, 360)) < 5
        for r, height in ((28, 3), (29, 3), (30, 4), (31, 5), (32, 6)):
            x, z = cx + round(r * math.cos(t)), cz + round(r * math.sin(t))
            if not gate:
                w.fill(x, y + 1, z, x, y + height, z, B("deepslate_bricks" if r == 28 else "stone_bricks"))
    for a in range(0, 360, 30):
        t = math.radians(a + 15)
        x, z = cx + round(31 * math.cos(t)), cz + round(31 * math.sin(t))
        w.fill(x, y + 6, z, x, y + 9, z, B("spruce_log", axis="y"))
        w.set(x, y + 10, z, B("glowstone"))
    for dx, dz in ((-10, -10), (10, -10), (-10, 10), (10, 10), (0, 0)):      # oslony na sniezki
        w.fill(cx + dx - 2, y + 1, cz + dz, cx + dx + 2, y + 2, cz + dz, B("snow_block"))

def factory(w):
    for dx in (-18, 4):
        house(w, 200 + dx, 70, -170, 10, 7, "bricks", "dark_oak", "south")
        for k in (-7, 7):
            w.fill(200 + dx + k, 75, -175, 200 + dx + k + 1, 92, -174, B("bricks"))
            w.set(200 + dx + k, 93, -175, B("campfire", lit="true", facing="north", signal_fire="true", waterlogged="false"))
    disc(w, 224, 70, -148, 8, B("polished_andesite"))

def railway(w, h):
    """Zamknieta petla: prostokat x=+-270, z=+-250 na wysokosci y=71, nasyp/wiadukt/tunel."""
    X, Z, y = 270, 250, 71
    cells = []
    cells += [(x, -Z, "east_west") for x in range(-X + 1, X)]
    cells += [(X, -Z, "south_west")] + [(X, z, "north_south") for z in range(-Z + 1, Z)]
    cells += [(X, Z, "north_west")] + [(x, Z, "east_west") for x in range(X - 1, -X, -1)]
    cells += [(-X, Z, "north_east")] + [(-X, z, "north_south") for z in range(Z - 1, -Z, -1)]
    cells += [(-X, -Z, "south_east")]
    for i, (x, z, shape) in enumerate(cells):
        straight = shape in ("east_west", "north_south")
        ax, az = (0, 1) if shape == "east_west" else (1, 0)
        ground = int(h[z + HALF, x + HALF])
        for k in range(-2, 3):
            px, pz = x + ax * k, z + az * k
            w.fill(px, y - 1, pz, px, y - 1, pz, B("stone_bricks"))
            w.fill(px, y, pz, px, y + 4, pz, AIR)
            if ground > y + 5:                   # tunel
                w.set(px, y + 5, pz, B("stone_bricks"))
                if abs(k) == 2:
                    w.fill(px, y, pz, px, y + 4, pz, B("stone_bricks"))
        if ground > y + 5 and i % 8 == 0:
            w.set(x, y + 5, z, B("glowstone"))
        if i % 12 == 0 and ground < y - 2:       # filary
            w.fill(x, max(ground, 40), z, x, y - 2, z, B("stone_bricks"))
        if straight and i % 8 == 0:
            w.set(x, y - 1, z, B("redstone_block"))
            w.set(x, y, z, B("powered_rail", shape=shape, powered="true", waterlogged="false"))
        else:
            w.set(x, y, z, B("rail", shape=shape, waterlogged="false"))
        if i % 24 == 4 and ground <= y + 5:
            lamp(w, x + ax * 2, y - 1, z + az * 2)

def stations(w):
    for sx, sz in ((0, -250), (0, 250), (-270, 0), (270, 0)):
        along_x = sx == 0
        inward = -1 if (sz if along_x else sx) > 0 else 1
        def put(a, b, y, block):                 # a = wzdluz torow, b = w glab od torow
            x, z = (sx + a, sz + inward * b) if along_x else (sx + inward * b, sz + a)
            w.set(x, y, z, block)
        for a in range(-12, 13):
            for b in range(2, 8):
                for y in range(71, 78):
                    put(a, b, y, AIR)
                put(a, b, 70, B("polished_andesite"))
                put(a, b, 75, B("dark_oak_slab", type="bottom", waterlogged="false"))
            if a % 6 == 0:
                for y in range(71, 75):
                    put(a, 6, y, B("spruce_log", axis="y"))
                put(a, 4, 74, B("lantern", hanging="true"))
        for a in range(-3, 4):
            put(a, 7, 71, B("spruce_planks"))

def paths_to_places(w, h):
    """Sciezki po terenie od wioski do stacji, areny i jarmarku."""
    for (x1, z1), (x2, z2) in (((0, 66), (0, 160)), ((0, -66), (0, -243)), ((-66, 0), (-263, 0)),
                               ((66, 0), (110, 0)), ((0, 220), (0, 243)), ((-30, 190), (-136, 200)),
                               ((200, -150), (263, -40))):
        steps = max(abs(x2 - x1), abs(z2 - z1))
        for i in range(steps + 1):
            x, z = round(x1 + (x2 - x1) * i / steps), round(z1 + (z2 - z1) * i / steps)
            for dx in range(-1, 2):
                for dz in range(-1, 2):
                    y = int(h[z + dz + HALF, x + dx + HALF])
                    if y > SEA and w.get(x + dx, y, z + dz) in (B("snow_block"), B("stone"), B("dirt")):
                        w.set(x + dx, y, z + dz, B("packed_mud"))
            if i % 18 == 9:
                y = int(h[z + HALF, x + 3 + HALF])
                if y > SEA and w.get(x + 3, y + 1, z) == AIR:
                    lamp(w, x + 3, y, z)

def nature(w, h, v, rng):
    snowb, snow = B("snow_block"), B("snow", layers=1)
    keep = [(0, 0, 80), (-170, 200, 42), (0, 190, 38), (200, -170, 45)]
    clumps = noise(rng, 70)
    for x, z in rng.integers(-HALF + 8, HALF - 8, (int(N * N * v["forest"]), 2)):
        x, z = int(x), int(z)
        if clumps[z + HALF, x + HALF] < -0.02 and rng.random() < 0.93:
            continue
        y = int(h[z + HALF, x + HALF])
        if y <= SEA + 1 or y > 125 or w.get(x, y, z) != snowb or w.get(x, y + 1, z) != AIR:
            continue
        if any(math.hypot(x - a, z - b) < r for a, b, r in keep):
            continue
        if abs(abs(x) - 270) < 10 or abs(abs(z) - 250) < 10 or abs(x) < 6 or abs(z) < 6:
            continue
        tree(w, x, y, z, int(rng.integers(6, 12)))
    # warstwa sniegu na terenie i koronach
    solid = {snowb, B("spruce_leaves", persistent="true", distance=7), B("stone"), B("dirt")}
    filled = w.a != AIR
    top = H - 1 - np.argmax(filled[::-1], axis=0)
    zz, xx = np.nonzero(np.isin(np.take_along_axis(w.a, top[None], 0)[0], list(solid)))
    w.a[top[zz, xx] + 1, zz, xx] = snow

# ---------- zapis ----------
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

def biomes_for(h2, lake2):
    """h2, lake2: 4x4 probki dla chunka."""
    names = np.full((4, 4), "snowy_plains", dtype=object)
    names[h2 > 90] = "grove"
    names[h2 > 112] = "frozen_peaks"
    names[h2 <= SEA + 2] = "snowy_beach"
    names[h2 < SEA - 3] = "frozen_ocean"
    names[lake2] = "frozen_river"
    return names

def chunk_nbt(w, h, lake, cx, cz):
    ix, iz = cx * 16 + HALF, cz * 16 + HALF
    sample = (slice(iz + 2, iz + 16, 4), slice(ix + 2, ix + 16, 4))
    names = biomes_for(h[sample], lake[sample])
    flat = names.reshape(-1)
    forest = (np.hypot(cx * 16 + 200, cz * 16) < 170)
    flat = ["minecraft:" + ("snowy_taiga" if forest and n == "snowy_plains" else n) for n in flat]
    bpal = sorted(set(flat))
    biomes = {"palette": bpal}
    if len(bpal) > 1:
        biomes["data"] = pack(np.tile([bpal.index(n) for n in flat], 4), max(1, (len(bpal) - 1).bit_length()))
    sections = []
    for s in range(H // 16):
        part = w.a[s * 16:s * 16 + 16, iz:iz + 16, ix:ix + 16].reshape(-1)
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
    return {"DataVersion": 3955, "xPos": cx, "zPos": cz, "yPos": Y0 // 16, "Status": "minecraft:full",
            "LastUpdate": Long(0), "InhabitedTime": Long(0), "isLightOn": Byte(0),
            "sections": sections, "block_entities": []}

def save(w, h, lake, out):
    os.makedirs(out + "/region", exist_ok=True)
    c = HALF // 16
    for rx in (-1, 0):
        for rz in (-1, 0):
            header, body, sector = bytearray(8192), bytearray(), 2
            for cz in range(max(rz * 32, -c), min(rz * 32 + 32, c)):
                for cx in range(max(rx * 32, -c), min(rx * 32 + 32, c)):
                    buf = io.BytesIO()
                    buf.write(b"\x0a\0\0"); nbt(buf, chunk_nbt(w, h, lake, cx, cz))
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

def preview(w, h, path_):
    colors = {"snow": (240, 244, 250), "snow_block": (232, 238, 246), "water": (40, 72, 120),
              "ice": (150, 195, 235), "spruce_leaves": (48, 88, 68), "stone": (130, 134, 142),
              "stone_bricks": (110, 112, 118), "packed_mud": (150, 115, 85), "red_wool": (180, 40, 40),
              "green_wool": (60, 120, 40), "white_wool": (225, 225, 225), "rail": (60, 40, 30),
              "powered_rail": (190, 150, 40), "glowstone": (255, 215, 110), "gravel": (135, 128, 125),
              "dark_oak_stairs": (75, 50, 30), "dark_oak_planks": (75, 50, 30), "mangrove_stairs": (130, 45, 45),
              "mangrove_planks": (130, 45, 45), "dark_oak_slab": (75, 50, 30), "polished_andesite": (140, 145, 145),
              "deepslate_bricks": (60, 60, 68), "bricks": (150, 90, 75)}
    lut = np.array([colors.get(n.split(":")[1], (120, 100, 80)) for n, _ in PALETTE], float)
    filled = (w.a != AIR) & (w.a != B("snow", layers=1))
    top = H - 1 - np.argmax(filled[::-1], axis=0)
    blocks = np.take_along_axis(w.a, top[None], 0)[0]
    img = lut[blocks]
    dy, dx = np.gradient(top.astype(float))
    img *= np.clip(1 + (dx + dy) * 0.07, 0.65, 1.2)[..., None]
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(path_)

def main(name, out):
    v = VARIANTS[name]
    rng = np.random.default_rng(v["seed"])
    w = World()
    h, lake = terrain(v, rng)
    base(w, h, lake, rng)
    railway(w, h)
    stations(w)
    village(w, rng)
    market(w, rng)
    arena(w)
    factory(w)
    paths_to_places(w, h)
    nature(w, h, v, rng)
    save(w, h, lake, out)
    datapack(out)
    preview(w, h, out + "/podglad.png")
    print("gotowe:", name)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
