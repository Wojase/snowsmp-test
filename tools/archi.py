# archi.py - zestaw architektoniczny SnowSMP. Wykonywany wewnatrz genworld.py (wspolne nazwy globalne).


def hsh(x, y, z, salt=0):
    n = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (salt * 2654435761)
    n &= 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFFFF) / 4294967296.0


TEX = {
    "stone": [("stone_bricks", 45), ("cracked_stone_bricks", 8), ("andesite", 12), ("polished_andesite", 10),
              ("tuff_bricks", 15), ("cobblestone", 10)],
    "stone_dark": [("deepslate_bricks", 40), ("cobbled_deepslate", 20), ("deepslate_tiles", 15),
                   ("cracked_deepslate_bricks", 10), ("polished_deepslate", 15)],
    "stone_light": [("stone_bricks", 35), ("calcite", 20), ("polished_diorite", 15), ("smooth_stone", 15), ("andesite", 15)],
    "court": [("polished_andesite", 30), ("stone_bricks", 25), ("cobblestone", 15), ("andesite", 15), ("gravel", 15)],
    "ginger": [("mud_bricks", 62), ("packed_mud", 23), ("terracotta", 15)],
    "ginger_dark": [("brown_terracotta", 55), ("mud_bricks", 45)],
    "icing": [("white_concrete", 60), ("white_concrete_powder", 20), ("calcite", 20)],
    "candy_court": [("smooth_quartz", 50), ("white_concrete", 25), ("pink_concrete", 10), ("calcite", 15)],
    "cherry": [("cherry_planks", 70), ("pink_terracotta", 15), ("pink_concrete", 15)],
    "snow": [("snow_block", 50), ("white_concrete_powder", 25), ("calcite", 25)],
    "snow_dark": [("packed_ice", 75), ("snow_block", 25)],
    "ice": [("packed_ice", 65), ("blue_ice", 35)],
    "quartz": [("smooth_quartz", 50), ("quartz_bricks", 25), ("calcite", 25)],
    "roof_dark": [("deepslate_tiles", 60), ("deepslate_bricks", 25), ("polished_deepslate", 15)],
    "planks": [("spruce_planks", 70), ("stripped_spruce_wood", 15), ("dark_oak_planks", 15)],
}


def TX(tex, x, y, z, salt=0):
    opts = TEX.get(tex)
    if not opts:
        return tex
    total = sum(p for _, p in opts)
    r = hsh(x, y, z, salt) * total
    for name, p in opts:
        r -= p
        if r < 0:
            return name
    return opts[-1][0]


def tset(w, x, y, z, tex, salt=0):
    w.set(x, y, z, B(TX(tex, x, y, z, salt)))


def stset(s, u, y, v, tex, salt=0):
    x, z = s.pos(u, v)
    tset(s.w, x, s.y + y, z, tex, salt)


THEMES = {
    "piernik": dict(wall="ginger", base="ginger_dark", trim="white_concrete", trim2="red_concrete",
                    stair="mud_brick_stairs", slab="mud_brick_slab", wallb="mud_brick_wall", walk="icing",
                    court="candy_court", roof="cherry", roof_stair="cherry_stairs", roof_stair2="quartz_stairs",
                    stripes=("red_concrete", "white_concrete"), finial=("gold_block", "glowstone", "gold_block"),
                    drip="white_concrete", banner=("red", "white"), floor="spruce_planks", moat=False),
    "balwan": dict(wall="snow", base="snow_dark", trim="packed_ice", trim2="blue_ice",
                   stair="polished_diorite_stairs", slab="polished_diorite_slab", wallb="diorite_wall", walk="snow",
                   court="snow", roof="ice", band="blue_ice", roof_stair="quartz_stairs", roof_stair2="prismarine_brick_stairs",
                   stripes=None, finial=("packed_ice", "blue_ice", "sea_lantern"),
                   drip=None, banner=("light_blue", "white"), floor="packed_ice", moat=True),
}


def cone_roof(w, cx, cz, y0, R0, th, steep=2.1):
    K = int(R0 * steep) + 1
    for k in range(K):
        rk = R0 * (1 - k / K)
        rr = int(math.ceil(rk)) + 1
        stair = th["roof_stair2"] if th.get("roof_stair2") and k % 4 == 3 else th["roof_stair"]
        for dx in range(-rr, rr + 1):
            for dz in range(-rr, rr + 1):
                d = math.hypot(dx, dz)
                if d > rk + 0.5:
                    continue
                x, z, y = cx + dx, cz + dz, y0 + k
                if d > rk - 0.6 and (dx or dz):
                    w.set(x, y, z, B(stair, **ST(facing_to(-dx, -dz))))
                else:
                    tset(w, x, y, z, th["roof"])
    top = y0 + K
    for i, b in enumerate(th["finial"]):
        w.set(cx, top + i, cz, B(b))
    w.set(cx, top + len(th["finial"]), cz, B("lightning_rod", facing="up", powered=F, waterlogged=F))
    return top

def round_tower(w, cx, cz, gy, r, H, th, roof=True, base_y=None, rng=None):
    """Okragla wieza. gy = poziom gruntu, H = wysokosc muru. base_y: start wspornikowy (bez fundamentu)."""
    start = gy + 1 if base_y is None else base_y
    for dx in range(-r - 3, r + 4):
        for dz in range(-r - 3, r + 4):
            d = math.hypot(dx, dz)
            x, z = cx + dx, cz + dz
            if base_y is None and d <= r + 1.5:
                for y in range(gy - 8, gy + 3):
                    tset(w, x, y, z, th["base"])
                if d > r + 0.5:
                    w.set(x, gy + 3, z, B(th["stair"], **ST(facing_to(-dx, -dz))))
            if d <= r + 0.5:
                for y in range(start, gy + H + 1):
                    if d > r - 1.6:
                        if th.get("stripes"):
                            ang = int((math.degrees(math.atan2(dz, dx)) % 360) / 30)
                            a, b = th["stripes"]
                            w.set(x, y, z, B(a if (y + ang) % 6 < 3 else b))
                        else:
                            tset(w, x, y, z, th["wall"] if y > gy + 2 else th["base"])
                        if (y - gy) % 9 == 0 and d > r - 0.6:
                            w.set(x, y, z, B(th.get("band", th["trim"])))
                    else:
                        w.set(x, y, z, AIR)
                if base_y is not None:
                    for k in range(0, 3):
                        if d <= r + 0.5 - k:
                            tset(w, x, start - 1 - k, z, th["base"])
                for y in range(start + 6, gy + H, 7):
                    if d <= r - 1.6:
                        tset(w, x, y, z, th["floor"])
            if r + 0.5 < d <= r + 1.5:
                w.set(x, gy + H, z, B(th["stair"], **ST(facing_to(-dx, -dz), "top")))
                tset(w, x, gy + H + 1, z, th["wall"])
    for lvl, y in enumerate(range(start + 3, gy + H - 1, 7)):
        for a in range(0, 360, 90):
            t = math.radians(a + 45 * (lvl % 2))
            for rr in (r, r - 1):
                x, z = cx + round(rr * math.cos(t)), cz + round(rr * math.sin(t))
                top_level = y > gy + H - 9
                w.fill(x, y, z, x, y + 1, z, B("glass") if top_level and rr == r else AIR)
        if r >= 3:
            w.set(cx, y + 2, cz, B("lantern", **HANG))
    if roof:
        return cone_roof(w, cx, cz, gy + H + 2, r + 2, th)
    for dx in range(-r - 2, r + 3):
        for dz in range(-r - 2, r + 3):
            d = math.hypot(dx, dz)
            x, z = cx + dx, cz + dz
            if d <= r + 1.5:
                tset(w, x, gy + H + 1, z, th["walk"])
            if r + 0.5 < d <= r + 1.5:
                ang = int((math.degrees(math.atan2(dz, dx)) % 360) / 18)
                tset(w, x, gy + H + 2, z, th["wall"])
                if ang % 2 == 0:
                    tset(w, x, gy + H + 3, z, th["wall"])
                    w.set(x, gy + H + 4, z, B(th["slab"], type="bottom", waterlogged=F))
    return gy + H + 4


def pyramid_roof(s, uc, vc, half, y0, th):
    k = 0
    while half - k >= 0:
        hk = half - k
        for u in range(uc - hk, uc + hk + 1):
            for v in range(vc - hk, vc + hk + 1):
                du, dv = u - uc, v - vc
                if max(abs(du), abs(dv)) == hk and hk > 0:
                    if abs(dv) == hk and abs(du) < hk:
                        inward = "south" if dv < 0 else "north"
                    else:
                        inward = "east" if du < 0 else "west"
                    s.set(u, y0 + k, v, th["roof_stair"], **ST(inward))
                else:
                    stset(s, u, y0 + k, v, th["roof"])
        k += 1
    for i, b in enumerate(th["finial"]):
        s.set(uc, y0 + k + i, vc, b)


def donjon(w, s, uc, vc, half, H, th, rng):
    for u in range(uc - half, uc + half + 1):
        for v in range(vc - half, vc + half + 1):
            edge = max(abs(u - uc), abs(v - vc))
            for y in range(-8, 1):
                stset(s, u, y, v, th["base"])
            for y in range(1, H + 1):
                if edge == half:
                    stset(s, u, y, v, th["base"] if y < 3 else th["wall"])
                    if y % 8 == 0:
                        s.set(u, y, v, th["trim"])
                else:
                    s.set(u, y, v, "air")
            for y in range(7, H, 7):
                if edge < half:
                    stset(s, u, y, v, th["floor"])
    for u in (uc - half - 1, uc + half + 1):
        for v in (vc - half, vc + half):
            for y in range(0, H - 1):
                stset(s, u, y, v, th["base"] if y < 3 else th["wall"])
            s.set(u, H - 1, v, th["stair"], **ST("west" if u > uc else "east", "top"))
    for v in (vc - half - 1, vc + half + 1):
        for u in (uc - half, uc + half):
            for y in range(0, H - 1):
                stset(s, u, y, v, th["base"] if y < 3 else th["wall"])
            s.set(u, H - 1, v, th["stair"], **ST("north" if v > vc else "south", "top"))
    for y in range(3, H - 3, 7):
        for k in range(-half + 2, half - 1, 3):
            for (u, v) in ((uc + k, vc - half), (uc + k, vc + half), (uc - half, vc + k), (uc + half, vc + k)):
                s.fill(u, y, v, u, y + 2, v, "glass_pane")
    for u in range(uc - half - 1, uc + half + 2):
        for v in range(vc - half - 1, vc + half + 2):
            du, dv = u - uc, v - vc
            edge = max(abs(du), abs(dv))
            if edge == half + 1:
                if abs(dv) == edge:
                    inward = "south" if dv < 0 else "north"
                else:
                    inward = "east" if du < 0 else "west"
                s.set(u, H, v, th["stair"], **ST(inward, "top"))
                stset(s, u, H + 1, v, th["wall"])
                if (u + v) % 2 == 0:
                    stset(s, u, H + 2, v, th["wall"])
                    s.set(u, H + 3, v, th["slab"], type="bottom", waterlogged=F)
            elif edge <= half:
                stset(s, u, H + 1, v, th["walk"])
    pyramid_roof(s, uc, vc, half - 2, H + 2, th)
    for su in (-1, 1):
        for sv in (-1, 1):
            x, z = s.pos(uc + su * (half + 1), vc + sv * (half + 1))
            round_tower(w, x, z, s.y, 2, H + 6, th, roof=True, base_y=s.y + H - 5, rng=rng)
    door_v = vc + half
    s.fill(uc - 1, 1, door_v, uc + 1, 4, door_v, "air")
    s.fill(uc - 2, 5, door_v, uc + 2, 5, door_v, th["trim2"])
    s.set(uc - 1, 4, door_v, th["stair"], **ST("east", "top"))
    s.set(uc + 1, 4, door_v, th["stair"], **ST("west", "top"))

def castle(w, name, m, rng, keep):
    th = THEMES[name]
    cx, cz, gy, _ = SITES[name]
    R, Hw = 22, 13
    r0 = R_OF[facing_to(-cx, -cz)]
    for dx in range(-R - 14, R + 15):
        for dz in range(-R - 14, R + 15):
            x, z = cx + dx, cz + dz
            d = max(abs(dx), abs(dz))
            w.fill(x, gy + 1, z, x, gy + 48, z, AIR)
            if d <= R + 1:
                for y in range(gy - 8, gy):
                    tset(w, x, y, z, th["base"])
                w.set(x, gy, z, P(TX(th["court"], x, gy, z)))
            elif th["moat"] and d <= R + 7:
                for y in range(gy - 8, gy - 1):
                    tset(w, x, y, z, th["base"])
                w.set(x, gy - 1, z, B("packed_ice"))
                w.set(x, gy, z, AIR)
            else:
                w.fill(x, gy - 6, z, x, gy, z, B("snow_block"))
    for side in range(4):
        s = S(w, cx, gy, cz, r0 + side)
        for u in range(-R, R + 1):
            for v in range(R - 2, R + 1):
                for y in range(-8, Hw):
                    stset(s, u, y, v, th["base"] if y < 3 else th["wall"])
                stset(s, u, Hw, v, th["walk"])
            stset(s, u, 0, R + 1, th["base"])
            stset(s, u, 1, R + 1, th["base"])
            s.set(u, 2, R + 1, th["stair"], **ST("north"))
            s.set(u, 7, R, th["trim"])
            s.set(u, Hw - 1, R + 1, th["stair"], **ST("north", "top"))
            stset(s, u, Hw, R + 1, th["wall"])
            stset(s, u, Hw + 1, R + 1, th["wall"])
            if u % 4 in (0, 1):
                stset(s, u, Hw + 2, R + 1, th["wall"])
                s.set(u, Hw + 3, R + 1, th["slab"], type="bottom", waterlogged=F)
            s.set(u, Hw + 1, R - 2, th["wallb"])
            if th.get("drip") and hsh(u, side, 3) < 0.4:
                s.fill(u, Hw - 1 - int(hsh(u, side, 5) * 3), R + 2, u, Hw - 1, R + 2, th["drip"])
        for u in range(-R + 6, R - 5, 6):
            if side == 0 and abs(u) <= 10:
                continue
            for y in range(0, 9):
                stset(s, u, y, R + 1, th["base"] if y < 3 else th["wall"])
            s.set(u, 9, R + 1, th["stair"], **ST("north"))
        for u in range(-R + 9, R - 5, 6):
            if side == 0 and abs(u) <= 10:
                continue
            s.fill(u, 3, R - 2, u, 4, R, "air")
            if th.get("banner"):
                s.set(u, Hw - 3, R + 1, th["banner"][(u // 6) % 2] + "_wall_banner", facing="south")
        if side in (1, 3):
            for k in range(Hw):
                u = -R + 4 + k
                for y in range(1, k + 1):
                    stset(s, u, y, R - 3, th["wall"])
                s.set(u, k + 1, R - 3, th["stair"], **ST("east"))
        x, z = s.pos(R, R)
        round_tower(w, x, z, gy, 5, Hw + 8, th, roof=True, rng=rng)
    s = S(w, cx, gy, cz, r0)
    s.fill(-3, 1, R - 3, 3, 8, R + 2, "air")
    for u in range(-3, 4):
        for v in range(R - 4, R + 2):
            s.set(u, 0, v, th["trim"], clear=True)
    s.fill(-4, 1, R + 1, -4, 10, R + 1, th["trim2"])
    s.fill(4, 1, R + 1, 4, 10, R + 1, th["trim2"])
    s.fill(-4, 9, R + 1, 4, 10, R + 1, th["trim2"])
    s.set(-3, 8, R + 1, th["stair"], **ST("east", "top"))
    s.set(3, 8, R + 1, th["stair"], **ST("west", "top"))
    s.set(-2, 8, R + 1, th["slab"], type="top", waterlogged=F)
    s.set(2, 8, R + 1, th["slab"], type="top", waterlogged=F)
    s.fill(-3, 6, R - 1, 3, 8, R - 1, "iron_bars")
    for k in (-4, 4):
        s.set(k, 4, R + 1, "waxed_copper_bulb", **BULB)
    for k in (-7, 7):
        for u in range(k - 3, k + 4):
            for v in range(R - 3, R + 4):
                edge = u in (k - 3, k + 3) or v in (R - 3, R + 3)
                for y in range(-8, Hw + 6):
                    if edge or y <= 0:
                        stset(s, u, y, v, th["base"] if y < 3 else th["wall"])
                    else:
                        s.set(u, y, v, "air")
                stset(s, u, Hw + 6, v, th["walk"])
                if edge:
                    s.set(u, Hw + 5, v, th.get("band", th["trim"]))
                    stset(s, u, Hw + 7, v, th["wall"])
                    if (u + v) % 2 == 0:
                        stset(s, u, Hw + 8, v, th["wall"])
                        s.set(u, Hw + 9, v, th["slab"], type="bottom", waterlogged=F)
        for y in (4, 10, 15):
            s.fill(k, y, R + 3, k, y + 1, R + 3, "glass_pane")
        s.set(k, Hw + 2, R + 4, th["banner"][0] + "_wall_banner", facing="south")
    for u in range(-3, 4):
        for y in range(Hw + 1, Hw + 6):
            for v in range(R - 3, R + 4):
                stset(s, u, y, v, th["wall"])
    for u in range(-4, 5):
        stset(s, u, Hw + 6, R + 3, th["wall"])
        if u % 2 == 0:
            stset(s, u, Hw + 7, R + 3, th["wall"])
    s.fill(-3, 1, R - 3, 3, 8, R + 3, "air")
    s.fill(-4, 9, R + 3, 4, 10, R + 3, th["trim2"])
    s.set(-3, 8, R + 3, th["stair"], **ST("east", "top"))
    s.set(3, 8, R + 3, th["stair"], **ST("west", "top"))
    s.fill(-3, 6, R + 1, 3, 8, R + 1, "iron_bars")
    for v in range(R + 4, R + 9):
        for u in range(-2, 3):
            s.set(u, 0, v, "spruce_planks", clear=True)
        s.set(-3, 1, v, "spruce_fence")
        s.set(3, 1, v, "spruce_fence")
    for v in range(R + 9, R + 20):
        for u in range(-2, 3):
            x, z = s.pos(u, v)
            w.set(x, gy, z, P(TX(th["court"], x, gy, z)))
        if v % 4 == 0:
            for k in (-4, 4):
                x, z = s.pos(k, v)
                lamppost(w, x, gy, z, 3)
    if keep:
        donjon(w, s, 0, -9, 6, 20, th, rng)
    cx2, cz2 = s.pos(0, 8)
    cyl(w, cx2, cz2, 5, gy + 1, gy + 1, B(th["trim"]))
    cyl(w, cx2, cz2, 3, gy + 2, gy + 2, B(th["trim2"]))
    w.set(cx2, gy + 3, cz2, B("lodestone"))
    for su in (-1, 1):
        for v in (6, 14):
            x, z = s.pos(su * 15, v)
            tset(w, x, gy + 1, z, th["base"])
            w.set(x, gy + 2, z, B("campfire", **CAMP))
        S_chest(s, su * 18, 1, -18, "south", "minecraft:chests/simple_dungeon")
        S_chest(s, su * 17, 1, -18, "south", "minecraft:chests/simple_dungeon")
    POI.setdefault("lochy", {})[name] = [cx2, cz2, gy + 1]
    POI.setdefault("ujecia", [])
    cam, tgt = s.pos(52, R + 58), s.pos(0, -4)
    POI["ujecia"].append([f"4x_{name}_zewnatrz", [cam[0], gy + 22, cam[1]], [tgt[0], gy + 14, tgt[1]], "dzien"])
    cam, tgt = s.pos(-14, R + 16), s.pos(-R, R)
    POI["ujecia"].append([f"4z_{name}_wieza", [cam[0], gy + 9, cam[1]], [tgt[0], gy + 18, tgt[1]], "dzien"])
    return s


def gingerbread(w, rng):
    s = castle(w, "piernik", None, rng, True)
    for u, v in ((-15, -2), (15, -2), (-12, 14), (12, 14)):
        x, z = s.pos(u, v)
        for y in range(s.y + 1, s.y + 7):
            w.set(x, y, z, B("red_concrete" if y % 2 else "white_concrete"))
        x2, z2 = s.pos(u + 1, v)
        w.set(x2, s.y + 6, z2, B("red_concrete"))
        w.set(x2, s.y + 5, z2, B("white_concrete"))
    for k in range(-16, 17, 4):
        for v in (17, 19):
            s.set(k, 1, v, ["lime_stained_glass", "red_stained_glass", "yellow_stained_glass", "purple_stained_glass"][(k // 4) % 4])
    for u in (-6, 6):
        s.set(u, 1, 2, "cake", bites=0)
        s.set(u, 1, 3, "red_candle", candles=4, lit=T, waterlogged=F)
    cam, tgt = s.pos(10, 16), s.pos(0, -4)
    POI["ujecia"].append(["4y_piernik_dziedziniec", [cam[0], s.y + 7, cam[1]], [tgt[0], s.y + 8, tgt[1]], "dzien"])


def snow_fortress(w, rng):
    s = castle(w, "balwan", None, rng, True)
    cxa, cza = s.pos(0, 8)
    for k in range(0, 360, 24):
        u, v = round(12 * math.cos(math.radians(k))), 8 + round(9 * math.sin(math.radians(k)))
        x, z = s.pos(u, v)
        if k % 72 == 0:
            w.fill(x, s.y + 1, z, x, s.y + 6, z, B("packed_ice"))
            w.set(x, s.y + 7, z, B("sea_lantern"))
        else:
            snowman(w, x, s.y, z, facing_to(cxa - x, cza - z))
    cam, tgt = s.pos(9, 18), s.pos(0, 2)
    POI["ujecia"].append(["4y_balwan_dziedziniec", [cam[0], s.y + 8, cam[1]], [tgt[0], s.y + 3, tgt[1]], "dzien"])

def retex(w, x1, z1, x2, z2, y1, y2, mapping):
    """Podmienia jednolite bloki na mieszanke tekstur (po nazwie bloku)."""
    x1, x2 = sorted((x1, x2)); z1, z2 = sorted((z1, z2))
    sub = w.a[y1 - Y0:y2 - Y0 + 1, z1 + HALF:z2 + HALF + 1, x1 + HALF:x2 + HALF + 1]
    for name, tex in mapping.items():
        bid = IDS.get((name, ()))
        if bid is None:
            continue
        ys, zs, xs = np.nonzero(sub == bid)
        for yy, zz, xx in zip(ys, zs, xs):
            x, y, z = x1 + int(xx), y1 + int(yy), z1 + int(zz)
            sub[yy, zz, xx] = B(TX(tex, x, y, z))


PALACE = dict(wall="quartz", base="stone_light", trim="smooth_quartz", trim2="gold_block", stair="quartz_stairs",
              slab="smooth_quartz_slab", wallb="diorite_wall", walk="quartz", roof="roof_dark",
              roof_stair="deepslate_tile_stairs", finial=("gold_block", "gold_block", "sea_lantern"),
              floor="planks", stripes=None)


def palace(w, rng):
    th = PALACE
    cx, cz, gy, _ = SITES["palac"]
    s = S(w, cx, gy, cz, R_OF[facing_to(-cx, -cz)])
    s.fill(-38, 1, -26, 38, 60, 56, "air")
    for u in range(-38, 39):
        for v in range(-26, 57):
            for y in range(-8, 1):
                stset(s, u, y, v, "snow_block" if y == 0 else th["base"])
    for u in range(-34, 35):
        for v in range(-18, 19):
            for y in range(-8, 2):
                stset(s, u, y, v, th["base"])
            stset(s, u, 2, v, "quartz")
    m = dict(wall="quartz_bricks", floor=("smooth_quartz", "polished_diorite"), pillar="quartz_pillar",
             light="sea_lantern", chand="sea_lantern", carpet="blue_carpet", dais="smooth_quartz",
             throne="quartz_stairs", loot="minecraft:chests/end_city_treasure", window="light_blue_stained_glass")
    h = S(w, cx, gy + 2, cz, R_OF[facing_to(-cx, -cz)])
    cu = boss_hall(h, -30, -14, 61, 29, 18, m, rng)
    for u in range(-27, 28, 6):
        for v in (-9, 0, 9):
            h.set(u, 19, v, "sea_lantern")
    # elewacje: boniowany parter, pietro, pilastry, okna
    for side, (ulen, vfix) in enumerate(((30, 14), (14, 30), (30, 14), (14, 30))):
        f = S(w, cx, gy + 2, cz, R_OF[facing_to(-cx, -cz)] + side)
        for u in range(-ulen, ulen + 1):
            for y in range(1, 19):
                stset(f, u, y, vfix, "stone_light" if y < 9 else "quartz")
            f.set(u, 9, vfix + 1, "smooth_quartz_slab", type="top", waterlogged=F)
            f.set(u, 18, vfix + 1, "quartz_stairs", **ST("north", "top"))
            f.set(u, 19, vfix + 1, "smooth_quartz")
            f.set(u, 19, vfix, "smooth_quartz")
            f.set(u, 20, vfix + 1, "quartz_pillar" if u % 4 == 0 else "diorite_wall", **({"axis": "y"} if u % 4 == 0 else {}))
            if u % 4 == 0:
                f.set(u, 21, vfix + 1, "gold_block" if u % 8 == 0 else "smooth_quartz_slab",
                      **({} if u % 8 == 0 else dict(type="bottom", waterlogged=F)))
        for u in range(-ulen + 2, ulen - 1, 4):
            f.fill(u, 10, vfix + 1, u, 17, vfix + 1, "quartz_pillar", axis="y")
            f.set(u, 9, vfix + 1, "smooth_quartz")
        for u in range(-ulen + 4, ulen - 3, 4):
            if side == 0 and abs(u) <= 10:
                continue
            f.fill(u - 1, 3, vfix, u + 1, 7, vfix, "light_blue_stained_glass_pane")
            f.fill(u - 1, 8, vfix, u + 1, 8, vfix, "chiseled_quartz_block")
            f.fill(u - 1, 11, vfix, u + 1, 16, vfix, "light_blue_stained_glass_pane")
            f.set(u - 1, 17, vfix + 1, "quartz_stairs", **ST("east", "top"))
            f.set(u + 1, 17, vfix + 1, "quartz_stairs", **ST("west", "top"))
            f.set(u, 17, vfix + 1, "gold_block")
            f.set(u, 10, vfix + 1, "quartz_stairs", **ST("north"))
    # portyk z kolumnami i frontonem
    for u in range(-11, 12):
        for v in range(15, 23):
            h.set(u, 0, v, "smooth_quartz", clear=True)
    for u in (-10, -6, -2, 2, 6, 10):
        h.fill(u, 1, 21, u, 17, 21, "quartz_pillar", axis="y")
        h.set(u, 1, 21, "chiseled_quartz_block"); h.set(u, 18, 21, "chiseled_quartz_block")
    h.fill(-12, 19, 14, 12, 20, 22, "smooth_quartz")
    h.fill(-12, 19, 22, 12, 19, 22, "quartz_stairs", **ST("north", "top"))
    for k in range(0, 13):
        y = 21 + k // 2 if False else 21 + k
        lo, hi = -12 + k, 12 - k
        if lo > hi:
            break
        for u in range(lo, hi + 1):
            for v in range(14, 23):
                if u in (lo, hi):
                    h.set(u, y, v, "deepslate_tile_stairs" if v < 22 else "quartz_stairs", **ST("east" if u == lo else "west"))
                else:
                    h.set(u, y, v, "smooth_quartz" if v == 22 else "deepslate_tiles")
        if k == 3:
            h.fill(-2, y, 22, 2, y + 1, 22, "gold_block")
    for i, v in enumerate(range(23, 25)):
        h.fill(-9, -i, v, 9, -i, v, "quartz_stairs", **ST("north"))
        h.fill(-9, -6, v, 9, -i - 1, v, "stone_bricks")
    # dach lamany
    for k in range(0, 7):
        for u in range(-31 + k, 32 - k):
            for v in range(-15 + k, 16 - k):
                edge = u in (-31 + k, 31 - k) or v in (-15 + k, 15 - k)
                if not edge:
                    if k == 6:
                        stset(h, u, 21 + k, v, "roof_dark")
                    continue
                if v == -15 + k and -31 + k < u < 31 - k:
                    f_ = "south"
                elif v == 15 - k and -31 + k < u < 31 - k:
                    f_ = "north"
                else:
                    f_ = "east" if u == -31 + k else "west"
                h.set(u, 21 + k, v, "deepslate_tile_stairs", **ST(f_))
        if k % 2 == 1:
            for u in range(-28 + k, 29 - k, 6):
                h.set(u, 22 + k, 15 - k, "dark_oak_trapdoor", **TD("south", "bottom", T))
    # beben i kopula
    x0, z0 = h.pos(0, 0)
    yb = h.y + 28
    cyl(w, x0, z0, 8, yb, yb + 7, B("smooth_quartz"), hollow=True)
    for a in range(0, 360, 30):
        t = math.radians(a)
        w.fill(x0 + round(8 * math.cos(t)), yb + 2, z0 + round(8 * math.sin(t)),
               x0 + round(8 * math.cos(t)), yb + 5, z0 + round(8 * math.sin(t)), B("light_blue_stained_glass"))
        w.fill(x0 + round(9 * math.cos(t)), yb, z0 + round(9 * math.sin(t)),
               x0 + round(9 * math.cos(t)), yb + 7, z0 + round(9 * math.sin(t)), B("quartz_pillar", axis="y"))
    cyl(w, x0, z0, 10, yb + 8, yb + 8, B("smooth_quartz"))
    R = 9
    for dx in range(-R, R + 1):
        for dy in range(0, R + 1):
            for dz in range(-R, R + 1):
                dd = math.sqrt(dx * dx + dy * dy + dz * dz)
                if R - 1.2 < dd <= R:
                    rib = dx == 0 or dz == 0 or abs(dx) == abs(dz)
                    w.set(x0 + dx, yb + 9 + dy, z0 + dz, B("gold_block" if rib else ("blue_ice" if (dx + dy + dz) % 3 else "packed_ice")))
    cyl(w, x0, z0, 2, yb + 18, yb + 21, B("gold_block"), hollow=True)
    w.set(x0, yb + 19, z0, B("sea_lantern"))
    cone_roof(w, x0, z0, yb + 22, 2, dict(PALACE, roof="gold_block", roof_stair="deepslate_tile_stairs"))
    # pawilony narozne
    for su in (-1, 1):
        for sv in (-1, 1):
            x, z = h.pos(su * 28, sv * 12)
            for dx in range(-5, 6):
                for dz in range(-5, 6):
                    for y in range(h.y + 1, h.y + 23):
                        if max(abs(dx), abs(dz)) == 5:
                            tset(w, x + dx, y, z + dz, "quartz" if y > h.y + 8 else "stone_light")
            cone_roof(w, x, z, h.y + 23, 6, dict(PALACE, roof="roof_dark"), steep=1.4)
            for k in (-2, 2):
                w.fill(x + k, h.y + 12, z + sv * 5, x + k, h.y + 18, z + sv * 5, B("light_blue_stained_glass"))
    # ogrod z fontanna i posagami
    for v in range(25, 56):
        for u in range(-3, 4):
            h.set(u, -2, v, "smooth_quartz" if abs(u) < 3 else "polished_diorite", clear=True)
        if v % 6 == 0:
            for u in (-6, 6):
                x, z = h.pos(u, v)
                lamppost(w, x, h.y - 2, z, 4)
        if v % 3 == 0:
            for u in (-14, -10, 10, 14):
                h.fill(u, -1, v, u, 0, v, "spruce_leaves", **LEAF)
    fx, fz = h.pos(0, 46)
    cyl(w, fx, fz, 7, h.y - 2, h.y - 1, B("smooth_quartz"))
    cyl(w, fx, fz, 6, h.y - 1, h.y - 1, B("packed_ice"))
    w.fill(fx, h.y - 1, fz, fx, h.y + 4, fz, B("blue_ice"))
    w.set(fx, h.y + 5, fz, B("sea_lantern"))
    for u in (-12, 12):
        x, z = h.pos(u, 26)
        nutcracker(w, x, h.y - 2, z)
    POI.setdefault("lochy", {})["palac"] = list(h.pos(cu, -10)) + [h.y + 1]
    POI.setdefault("ujecia", [])
    cam, tgt = h.pos(44, 92), h.pos(0, 0)
    POI["ujecia"].append(["4x_palac_zewnatrz", [cam[0], gy + 34, cam[1]], [tgt[0], gy + 18, tgt[1]], "zachod"])
    cam, tgt = h.pos(14, 40), h.pos(0, 18)
    POI["ujecia"].append(["4z_palac_portyk", [cam[0], gy + 8, cam[1]], [tgt[0], gy + 14, tgt[1]], "dzien"])
    cam, tgt = h.pos(cu + 8, 11), h.pos(cu, -12)
    POI["ujecia"].append(["4y_palac_sala", [cam[0], h.y + 10, cam[1]], [tgt[0], h.y + 4, tgt[1]], "dzien"])

TEX["witch"] = [("tuff_bricks", 40), ("polished_tuff", 12), ("deepslate_bricks", 25), ("cobbled_deepslate", 10), ("tuff", 13)]
TEX["crypt"] = [("deepslate_bricks", 45), ("cracked_deepslate_bricks", 20), ("cobbled_deepslate", 15),
                ("polished_blackstone_bricks", 10), ("deepslate_tiles", 10)]
WITCH = dict(wall="witch", base="stone_dark", trim="polished_tuff", stair="deepslate_brick_stairs",
             slab="deepslate_brick_slab", walk="witch", roof="roof_dark", roof_stair="deepslate_tile_stairs",
             roof_stair2="purpur_stairs", finial=("amethyst_block", "blue_ice", "sea_lantern"), floor="planks",
             stripes=None)
_witch_old = witch_tower
_crypt_old = krampus_crypt


def witch_tower(w, rng):
    _witch_old(w, rng)
    cx, cz, gy, _ = SITES["wiedzma"]
    R, Ht = 7, 46
    w.fill(cx - 12, gy + Ht + 1, cz - 12, cx + 12, gy + Ht + 30, cz + 12, AIR)
    retex(w, cx - 18, cz - 18, cx + 18, cz + 18, gy - 6, gy + Ht + 1, {"tuff_bricks": "witch", "polished_tuff": "witch"})
    for dx in range(-R - 2, R + 3):
        for dz in range(-R - 2, R + 3):
            d = math.hypot(dx, dz)
            if R + 0.5 < d <= R + 1.5:
                w.set(cx + dx, gy + Ht - 1, cz + dz, B("deepslate_brick_stairs", **ST(facing_to(-dx, -dz), "top")))
                tset(w, cx + dx, gy + Ht, cz + dz, "witch")
                w.set(cx + dx, gy + Ht + 1, cz + dz, B("deepslate_brick_wall"))
            elif d <= R + 0.5:
                tset(w, cx + dx, gy + Ht, cz + dz, "witch")
    cone_roof(w, cx, cz, gy + Ht + 2, R + 1, WITCH, steep=2.6)
    for k, (a, hgt) in enumerate(((40, 24), (160, 32), (280, 18))):
        t = math.radians(a)
        x, z = cx + round((R + 2) * math.cos(t)), cz + round((R + 2) * math.sin(t))
        round_tower(w, x, z, gy, 2, hgt + 7, WITCH, roof=True, base_y=gy + hgt, rng=rng)


def krampus_crypt(w, rng):
    _crypt_old(w, rng)
    cx, cz, gy, _ = SITES["krampus"]
    retex(w, cx - 30, cz - 30, cx + 30, cz + 30, gy - 20, gy + 16,
          {"deepslate_bricks": "crypt", "deepslate_tiles": "crypt"})

# ------------------------------------------------------------------ mapa: rzeka, klify, roslinnosc
RIVER_PTS = [(70, -250), (110, -180), (150, -112), (205, -88), (262, -70), (330, -45), (400, -30), (520, -20)]
RIVER = None
_terrain_old = terrain
_nature_old = nature


def seg_dist(px, pz, ax, az, bx, bz):
    vx, vz = bx - ax, bz - az
    t = np.clip(((px - ax) * vx + (pz - az) * vz) / (vx * vx + vz * vz), 0, 1)
    return np.hypot(px - (ax + t * vx), pz - (az + t * vz))


def terrain(v, rng):
    global RIVER
    h, lake = _terrain_old(v, rng)
    z, x = np.mgrid[-HALF:HALF, -HALF:HALF].astype(np.float32)
    wob = noise(np.random.default_rng(91), 40) * 18
    d = np.full(h.shape, 1e9, np.float32)
    for (ax, az), (bx, bz) in zip(RIVER_PTS, RIVER_PTS[1:]):
        d = np.minimum(d, seg_dist(x + wob, z - wob, ax, az, bx, bz))
    bank = np.clip((d - 4) / 14, 0, 1)
    carved = (SEA - 3) * (1 - bank) + h * bank
    h = np.where((d < 18) & (h > SEA - 3), np.rint(np.minimum(h, carved)), h).astype(np.int16)
    RIVER = (d < 5.5) & (h <= SEA)
    rad = np.hypot(x, z)
    cn = noise(np.random.default_rng(92), 60)
    cliff = (rad > 330) & (cn > 0.08) & (h >= SEA - 1) & (h < SEA + 9) & ~RIVER
    h = np.where(cliff, np.maximum(h, SEA + 8 + (cn * 20).astype(np.int16)), h).astype(np.int16)
    return h, lake | RIVER


def birch(w, x, y, z, height, rng):
    leaf = B("birch_leaves", **LEAF)
    for i in range(height - 3, height + 2):
        r = 2 if i < height else 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if dx * dx + dz * dz <= r * r + 1 and rng.random() < 0.9:
                    w.set(x + dx, y + i, z + dz, leaf)
    w.fill(x, y + 1, z, x, y + height, z, B("birch_log", axis="y"))


def dead_tree(w, x, y, z, height, rng):
    w.fill(x, y + 1, z, x, y + height, z, B("spruce_log", axis="y"))
    for k in range(3):
        hh = y + height - 1 - k * 2
        dx, dz = [(1, 0), (-1, 0), (0, 1), (0, -1)][int(rng.integers(4))]
        for L in (1, 2):
            w.set(x + dx * L, hh + (L == 2), z + dz * L, B("spruce_log", axis="x" if dx else "z"))


def nature(w, h, v, rng):
    _nature_old(w, h, v, rng)
    snowb = B("snow_block")

    def free(x, z, margin=8):
        if any(math.hypot(x - a, z - b) < r for a, b, r in KEEP):
            return False
        if any(math.hypot(x - a, z - b) < r + margin for a, b, _, r in SITES.values()):
            return False
        if any(math.hypot(x - a, z - b) < 18 for a, b in POI.get("pawilony", [])):
            return False
        return True
    gn = noise(np.random.default_rng(93), 50)
    for _ in range(9000):
        x, z = (int(c) for c in rng.integers(-430, 430, 2))
        y = ground(h, x, z)
        if y <= SEA + 1 or y > 125 or w.get(x, y, z) != snowb or w.get(x, y + 1, z) != AIR or not free(x, z):
            continue
        g = gn[z + HALF, x + HALF]
        r = rng.random()
        if g > 0.22 and r < 0.5:
            birch(w, x, y, z, int(rng.integers(6, 9)), rng)
        elif r < 0.05:
            dead_tree(w, x, y, z, int(rng.integers(4, 7)), rng)
        elif r < 0.35:
            w.set(x, y + 1, z, B("spruce_leaves", **LEAF))
            if rng.random() < 0.5:
                w.set(x + 1, y + 1, z, B("spruce_leaves", **LEAF))
        elif r < 0.42:
            w.set(x, y + 1, z, B("sweet_berry_bush", age=3))
    for _ in range(70):
        x, z = int(rng.integers(-330, -170)), int(rng.integers(-420, -320))
        y = ground(h, x, z)
        if y <= SEA + 1 or not free(x, z):
            continue
        hh = int(rng.integers(4, 18))
        for k in range(hh):
            rr = 1 if k < hh * 0.35 else 0
            for dx in range(-rr, rr + 1):
                for dz in range(-rr, rr + 1):
                    if abs(dx) + abs(dz) <= rr:
                        w.set(x + dx, y + 1 + k, z + dz, B("packed_ice"))
    path_ids = {B("dirt_path"), B("coarse_dirt")}
    zs, xs = np.nonzero(RIVER)
    for zi, xi in zip(zs[::2], xs[::2]):
        x, z = int(xi) - HALF, int(zi) - HALF
        if not (-HALF + 8 < x < HALF - 8 and -HALF + 8 < z < HALF - 8):
            continue
        hit = False
        for dx in (-7, 0, 7):
            for dz in (-7, 0, 7):
                px, pz = x + dx, z + dz
                if w.get(px, ground(h, px, pz), pz) in path_ids:
                    hit = True
        if hit:
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    if ground(h, x + dx, z + dz) <= SEA + 1:
                        w.set(x + dx, SEA + 2, z + dz, P("spruce_planks"))

# ------------------------------------------------------------------ drogi: kreta siec sciezek (A* po terenie)
import heapq


def trail_costs(h, used):
    g = 2
    hs = h[::g, ::g].astype(np.float32)
    gy_, gx_ = np.gradient(hs)
    slope = np.hypot(gx_, gy_)
    cost = 1.0 + slope ** 2 * 3.0 + (noise(np.random.default_rng(94), 30)[::g, ::g] + 0.5) * 1.2
    water = hs <= SEA
    cost[water] = 60.0
    if RIVER is not None:
        cost[RIVER[::g, ::g]] = 12.0
    zz, xx = np.mgrid[-HALF:HALF:g, -HALF:HALF:g]
    for a, b, r in KEEP:
        cost[np.hypot(xx - a, zz - b) < r - 6] += 25
    for a, b, _, r in SITES.values():
        cost[np.hypot(xx - a, zz - b) < r - 8] += 25
    cost[used] *= 0.35
    return cost


def astar(cost, start, goal):
    n = cost.shape[0]
    sx, sz = start
    gx, gz = goal
    dist = {(sx, sz): 0.0}
    prev = {}
    pq = [(0.0, sx, sz)]
    steps = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414))
    while pq:
        f, x, z = heapq.heappop(pq)
        if (x, z) == (gx, gz):
            break
        d0 = dist[(x, z)]
        for dx, dz, L in steps:
            nx, nz = x + dx, z + dz
            if not (0 <= nx < n and 0 <= nz < n):
                continue
            nd = d0 + L * (cost[nz, nx] + cost[z, x]) * 0.5
            if nd < dist.get((nx, nz), 1e18):
                dist[(nx, nz)] = nd
                prev[(nx, nz)] = (x, z)
                heapq.heappush(pq, (nd + 0.9 * math.hypot(gx - nx, gz - nz), nx, nz))
    path, cur = [], (gx, gz)
    while cur in prev:
        path.append(cur)
        cur = prev[cur]
    path.append((sx, sz))
    return path[::-1]


def paths_to_places(w, h, rng):
    g = 2
    used = np.zeros((N // g, N // g), bool)
    paw = POI["pawilony"]
    hubs = [(0, -86), (0, 70), (-70, 0), (70, 0)]
    routes = [((0, -86), tuple(paw[0])), ((0, 70), (0, 157)), ((-70, 0), tuple(paw[2])), ((70, 0), tuple(paw[3])),
              ((-30, 196), (-134, 200)), ((26, 202), tuple(paw[1])), ((45, -45), (176, -142)), ((70, 0), (100, 58))]
    for name, (x, z, y, r) in SITES.items():
        dd = math.hypot(x, z)
        tx, tz = int(x - x / dd * (r - 4)), int(z - z / dd * (r - 4))
        cands = hubs + [tuple(p) for p in paw] + [(0, 190), (200, -140)]
        start = min(cands, key=lambda p: math.hypot(p[0] - tx, p[1] - tz))
        routes.append((start, (tx, tz)))
    ly = POI.get("lochy", {}).get("yeti")
    if ly:
        routes.append((tuple(paw[0]), (ly[0] + 50, ly[1])))
    lamp_every = 0
    for (x1, z1), (x2, z2) in routes:
        cost = trail_costs(h, used)
        a = ((x1 + HALF) // g, (z1 + HALF) // g)
        b = ((x2 + HALF) // g, (z2 + HALF) // g)
        cells = astar(cost, a, b)
        pts = []
        for cx_, cz_ in cells:
            used[cz_, cx_] = True
            pts.append((cx_ * g - HALF, cz_ * g - HALF))
        for i, (x, z) in enumerate(pts):
            near_village = math.hypot(x, z) < 160
            width = 1 if not near_village and rng.random() < 0.6 else 2
            for dx in range(-width + 1, width + 1):
                for dz in range(-width + 1, width + 1):
                    px, pz = x + dx, z + dz
                    yy = ground(h, px, pz)
                    if yy <= SEA:
                        continue
                    top = w.get(px, yy, pz)
                    if top in (B("snow_block"), B("dirt"), B("stone"), B("andesite"), B("tuff"), B("calcite"), B("diorite")) \
                            and w.get(px, yy + 1, pz) == AIR:
                        r_ = rng.random()
                        if r_ < 0.45:
                            w.set(px, yy, pz, P("dirt_path"))
                        elif r_ < 0.65:
                            w.set(px, yy, pz, P("coarse_dirt"))
                        elif r_ < 0.75:
                            w.set(px, yy, pz, P("packed_mud"))
                        elif r_ < 0.85:
                            w.set(px, yy, pz, B("coarse_dirt"))
            if near_village and i % 12 == 6:
                lx, lz = x + 3, z
                ly_ = ground(h, lx, lz)
                if ly_ > SEA and w.get(lx, ly_ + 1, lz) == AIR:
                    lamppost(w, lx, ly_, lz, 3)

# ------------------------------------------------------------------ oltarze bossow (lodestone przy kazdej arenie)
_nature_altars_old = nature


def _full(b):
    name, props = PALETTE[b]
    return not props and name not in ("minecraft:air", "minecraft:water", "minecraft:cave_air", "minecraft:lava")


def altars(w):
    LODE, WATER = B("lodestone"), B("water")
    for boss, (ax, az, ay) in POI.get("lochy", {}).items():
        have = any(w.get(ax + dx, ay + dy, az + dz) == LODE
                   for dx in range(-8, 9) for dz in range(-8, 9) for dy in range(-2, 9))
        if have:
            continue
        # BFS po podlodze z centrum areny: oltarz musi stac w tej samej sali (bez przechodzenia przez sciany)
        def walk(x, y, z):
            return (w.get(x, y, z) in (AIR, WATER) and w.get(x, y + 1, z) in (AIR, WATER)
                    and _full(w.get(x, y - 1, z)))
        start = None
        seeds = sorted(((dx * dx + dz * dz, abs(dy)), (ax + dx, ay + dy, az + dz))
                       for dx in range(-6, 7) for dz in range(-6, 7) for dy in (0, 1, -1, 2))
        for _, c in seeds:
            if walk(*c):
                start = c
                break
        if not start:
            print("UWAGA: arena bez podlogi:", boss)
            continue
        prev, queue, cand = {start: None}, [start], []
        while queue:
            c = queue.pop(0)
            x, y, z = c
            d = math.hypot(x - ax, z - az)
            if 4 <= d <= 7:
                cand.append((abs(d - 5.5), c))
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for dy in (0, 1, -1):
                    n = (x + dx, y + dy, z + dz)
                    if n not in prev and abs(n[0] - ax) <= 8 and abs(n[2] - az) <= 8 and abs(n[1] - ay) <= 3 and walk(*n):
                        prev[n] = c
                        queue.append(n)
                        break
        if not cand:
            print("UWAGA: brak miejsca na oltarz:", boss)
            continue
        best = min(cand)[1]
        stand = prev[best]
        if prev.get(stand):
            stand = prev[stand]
        POI.setdefault("oltarze", {})[boss] = {"oltarz": list(best), "stoj": list(stand)}
        x, y, z = best
        wet = w.get(x, y, z) == WATER
        w.set(x, y, z, LODE)
        w.set(x, y + 1, z, B("soul_lantern", hanging=F, waterlogged=T if wet else F))
        dx, dz = x - ax, z - az
        n = math.hypot(dx, dz) or 1
        sx, sz = x + round(dx / n), z + round(dz / n)
        if (sx, sz) != (x, z) and w.get(sx, y, sz) in (AIR, WATER) and _full(w.get(sx, y - 1, sz)):
            swet = w.get(sx, y, sz) == WATER
            rot = round(math.degrees(math.atan2(-(ax - sx), (az - sz))) / 22.5) % 16
            w.set(sx, y, sz, B("dark_oak_sign", rotation=rot, waterlogged=T if swet else F))
            msgs = [json.dumps({"text": t, "bold": i == 1}) for i, t in enumerate(["", "OŁTARZ", "Kliknij lodestone,", "by wezwać bossa"])]
            empty = [json.dumps({"text": ""})] * 4
            w.be[(sx, y, sz)] = {"front_text": {"messages": msgs, "color": "white", "has_glowing_text": Byte(1)},
                                 "back_text": {"messages": empty, "color": "black", "has_glowing_text": Byte(0)},
                                 "is_waxed": Byte(1)}
        print("oltarz:", boss, best)


def nature(w, h, v, rng):
    _nature_altars_old(w, h, v, rng)
    altars(w)

# ------------------------------------------------------------------ metro pod Create: bez torow vanilla, luki w rogach
METRO_R = 12


def metro_rails(w):
    """Tory Create kladzie mod (/snowmetro buduj); tu tylko poszerzamy rogi tunelu pod luki o promieniu METRO_R."""
    X, Z = 270, 250
    rho = METRO_R - 0.5
    soft = {AIR, B("water"), B("ice"), B("gravel"), B("dirt"), B("snow_block"), B("sand"), B("snow")}
    for cx, cz in ((X, -Z), (X, Z), (-X, Z), (-X, -Z)):
        hx, vz = -int(np.sign(cx)), -int(np.sign(cz))
        ox, oz = cx + 0.5 + hx * rho, cz + 0.5 + vz * rho
        pts = [(ox - hx * rho * math.cos(f), oz - vz * rho * math.sin(f))
               for f in np.linspace(0, math.pi / 2, 60)]
        cells = {}
        for px, pz in pts:
            for dx in range(-6, 7):
                for dz in range(-6, 7):
                    x, z = int(math.floor(px)) + dx, int(math.floor(pz)) + dz
                    d = math.hypot(x + 0.5 - px, z + 0.5 - pz)
                    cells[(x, z)] = min(cells.get((x, z), 99), d)
        for (x, z), d in cells.items():                       # obudowa
            if 3.5 < d <= 4.6:
                for y in range(MY - 1, MY + 7):
                    b = w.get(x, y, z)
                    if b in soft and b != AIR:
                        w.set(x, y, z, B("deepslate_tiles"))
            if d <= 4.6:
                for y in (MY - 2, MY + 7):
                    if w.get(x, y, z) in soft:
                        w.set(x, y, z, B("deepslate"))
        for i, ((x, z), d) in enumerate(sorted(cells.items())):  # wnetrze
            if d <= 3.5:
                w.fill(x, MY, z, x, MY + 5, z, AIR)
                w.set(x, MY - 1, z, B("polished_deepslate" if d <= 0.8 else "deepslate_tiles"))
                w.set(x, MY + 6, z, B("tuff_bricks"))
        # zamurowanie starego kanciastego rogu po zewnetrznej stronie luku
        x0, x1 = sorted((cx, cx + hx * METRO_R)); z0, z1 = sorted((cz, cz + vz * METRO_R))
        for x in range(x0 - 4, x1 + 5):
            for z in range(z0 - 4, z1 + 5):
                if math.hypot(x + 0.5 - ox, z + 0.5 - oz) > rho + 3.5:
                    for y in range(MY, MY + 6):
                        if w.get(x, y, z) == AIR:
                            w.set(x, y, z, B("deepslate_tiles"))
        for k, (px, pz) in enumerate(pts[5::12]):
            w.set(int(math.floor(px)), MY + 6, int(math.floor(pz)), B("sea_lantern"))

_datapack_metro_old = datapack


def datapack(out):
    _datapack_metro_old(out)
    # kolejnosc stacji zgodnie z ruchem wskazowek zegara (kierunek jazdy pociagu)
    order = sorted(METRO, key=lambda m: (math.atan2(m[1], m[0]) + math.pi / 2) % (2 * math.pi))
    PAW = {m[2]: p for m, p in zip(METRO, POI.get("pawilony", []))}
    json.dump({"y": MY, "x": 270, "z": 250, "r": METRO_R,
               "stacje": [[sx, sz, name, PAW.get(name, [sx, sz])] for sx, sz, name, _ in order]},
              open(out + "/snowsmp_metro.json", "w", encoding="utf-8"), ensure_ascii=False)

_save_checked_old = save


def save(w, h, lake, out):
    used = set(np.unique(w.a).tolist())
    bad = sorted({PALETTE[i][0] for i in used if PALETTE[i][0][len("minecraft:"):] in TEX
                  and PALETTE[i][0][len("minecraft:"):] not in ("stone", "snow", "ice")})  # te sa tez prawdziwymi blokami
    if bad:
        raise ValueError("Aliasy tekstur zapisane jako bloki (uzyj tset/TX): " + ", ".join(bad))
    _save_checked_old(w, h, lake, out)

# ------------------------------------------------------------------ strefy chronione (mod: naprawa / blokada)
STREFY_NAZWY = {"wiedzma": "Wieża Lodowej Wiedźmy", "krampus": "Krypta Krampusa", "piernik": "Piernikowy Zamek",
                "balwan": "Śnieżna Forteca", "palac": "Pałac Dziadka do Orzechów", "yeti": "Jaskinia Yeti",
                "kraken": "Kopuła Krakena"}
_datapack_strefy_old = datapack


def datapack(out):
    _datapack_strefy_old(out)
    strefy = []
    for name, (cx, cz, gy, r) in SITES.items():
        if name in STREFY_NAZWY:
            strefy.append({"id": name, "nazwa": STREFY_NAZWY[name], "x": cx, "z": cz, "r": r + 14,
                           "ymin": gy - 25, "ymax": gy + 75, "tryb": "napraw"})
    lochy = POI.get("lochy", {})
    if "yeti" in lochy:
        x, z, y = lochy["yeti"]
        strefy.append({"id": "yeti", "nazwa": STREFY_NAZWY["yeti"], "x": x, "z": z, "r": 34,
                       "ymin": y - 15, "ymax": y + 30, "tryb": "napraw"})
    if "kraken" in lochy:
        x, z, y = lochy["kraken"]
        strefy.append({"id": "kraken", "nazwa": STREFY_NAZWY["kraken"], "x": x, "z": z, "r": 30,
                       "ymin": y - 12, "ymax": SEA + 12, "tryb": "napraw"})
    for sx, sz, sname, _ in METRO:
        strefy.append({"id": "metro_" + sname.lower(), "nazwa": "Metro: stacja " + sname, "x": sx, "z": sz, "r": 25,
                       "ymin": MY - 3, "ymax": MY + 12, "tryb": "blokada"})
    json.dump({"strefy": strefy, "metro": {"x": 270, "z": 250, "y": MY, "szer": 5}},
              open(out + "/snowsmp_strefy.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ------------------------------------------------------------------ tablice z rozkladem na stacjach
_metro_station_old = metro_station


def metro_station(w, h, sx, sz, name, color):
    _metro_station_old(w, h, sx, sz, name, color)
    order = sorted(METRO, key=lambda m: (math.atan2(m[1], m[0]) + math.pi / 2) % (2 * math.pi))
    names = [m[2] for m in order]
    nxt = names[(names.index(name) + 1) % len(names)]
    s = S(w, sx, 0, sz, R_OF[facing_to(*metro_pin(sx, sz))])
    for sg in (-1, 1):
        for u in (-9, 9):
            S_sign(s, u, MY + 3, sg * 7, "north" if sg > 0 else "south",
                   ["Rozkład jazdy", "→ " + nxt, "co ok. 1,5 min", "postój 15 s"])