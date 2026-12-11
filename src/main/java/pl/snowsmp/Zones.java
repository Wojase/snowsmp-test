package pl.snowsmp;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.Reader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.ChatFormatting;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.BucketItem;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.level.storage.LevelResource;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent;
import net.neoforged.neoforge.event.level.BlockEvent;
import net.neoforged.neoforge.event.level.ExplosionEvent;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/**
 * Strefy chronione z world/snowsmp_strefy.json.
 * "napraw": dungeony bossow - wolno niszczyc i budowac, ale po DELAY bez graczy w poblizu wszystko wraca do oryginalu.
 * "blokada": metro (tunel, stacje) - nie da sie niszczyc ani stawiac (tryb kreatywny moze).
 */
public class Zones {
    public static final long DELAY = 20L * 60 * 5;       // 5 minut od ostatniej zmiany
    private static final int CLEAR = 12;                 // nikt blizej niz tyle kratek
    private static final int PER_TICK = 300;

    public record Zone(String id, String name, int x, int z, int r, int ymin, int ymax, boolean repair) {
        boolean contains(BlockPos p) {
            long dx = p.getX() - x, dz = p.getZ() - z;
            return p.getY() >= ymin && p.getY() <= ymax && dx * dx + dz * dz <= (long) r * r;
        }
    }

    private final List<Zone> zones = new ArrayList<>();
    private int metroX, metroZ, metroY, metroW;
    private boolean paused;
    private final Map<UUID, String> where = new HashMap<>();

    // ------------------------------------------------------------------ zapis oryginalow
    static class Entry {
        BlockState state;
        CompoundTag be;
        long changed;
        String zone;
    }

    public static class Data extends SavedData {
        final Map<BlockPos, Entry> pending = new HashMap<>();

        static Data get(ServerLevel level) {
            return level.getDataStorage().computeIfAbsent(new SavedData.Factory<>(Data::new, Data::load, null), "snowsmp_strefy");
        }

        static Data load(CompoundTag tag, HolderLookup.Provider reg) {
            Data d = new Data();
            var blocks = reg.lookupOrThrow(Registries.BLOCK);
            for (Tag t : tag.getList("p", Tag.TAG_COMPOUND)) {
                CompoundTag c = (CompoundTag) t;
                Entry e = new Entry();
                e.state = NbtUtils.readBlockState(blocks, c.getCompound("s"));
                e.be = c.contains("be") ? c.getCompound("be") : null;
                e.changed = c.getLong("t");
                e.zone = c.getString("z");
                d.pending.put(BlockPos.of(c.getLong("pos")), e);
            }
            return d;
        }

        @Override
        public CompoundTag save(CompoundTag tag, HolderLookup.Provider reg) {
            ListTag list = new ListTag();
            pending.forEach((pos, e) -> {
                CompoundTag c = new CompoundTag();
                c.putLong("pos", pos.asLong());
                c.put("s", NbtUtils.writeBlockState(e.state));
                if (e.be != null) {
                    c.put("be", e.be);
                }
                c.putLong("t", e.changed);
                c.putString("z", e.zone);
                list.add(c);
            });
            tag.put("p", list);
            return tag;
        }
    }

    // ------------------------------------------------------------------ strefy
    @SubscribeEvent
    public void onStarted(ServerStartedEvent event) {
        zones.clear();
        metroW = 0;
        Path file = event.getServer().getWorldPath(LevelResource.ROOT).resolve("snowsmp_strefy.json");
        if (!Files.exists(file)) {
            return;
        }
        try (Reader rd = Files.newBufferedReader(file)) {
            JsonObject o = JsonParser.parseReader(rd).getAsJsonObject();
            for (JsonElement el : o.getAsJsonArray("strefy")) {
                JsonObject s = el.getAsJsonObject();
                zones.add(new Zone(s.get("id").getAsString(), s.get("nazwa").getAsString(), s.get("x").getAsInt(),
                        s.get("z").getAsInt(), s.get("r").getAsInt(), s.get("ymin").getAsInt(), s.get("ymax").getAsInt(),
                        "napraw".equals(s.get("tryb").getAsString())));
            }
            if (o.has("metro")) {
                JsonObject m = o.getAsJsonObject("metro");
                metroX = m.get("x").getAsInt();
                metroZ = m.get("z").getAsInt();
                metroY = m.get("y").getAsInt();
                metroW = m.get("szer").getAsInt();
            }
        } catch (Exception e) {
            zones.clear();
            org.slf4j.LoggerFactory.getLogger("SnowSMP/Strefy").error("Nie wczytano snowsmp_strefy.json", e);
        }
        org.slf4j.LoggerFactory.getLogger("SnowSMP/Strefy").info("Strefy chronione: {}", zones.size());
    }

    public List<Zone> zones() {
        return zones;
    }

    private boolean inMetroTunnel(BlockPos p) {
        if (metroW == 0 || p.getY() < metroY - 2 || p.getY() > metroY + 8) {
            return false;
        }
        int x = p.getX(), z = p.getZ();
        boolean ns = Math.abs(Math.abs(x) - metroX) <= metroW && Math.abs(z) <= metroZ + metroW;
        boolean ew = Math.abs(Math.abs(z) - metroZ) <= metroW && Math.abs(x) <= metroX + metroW;
        return ns || ew;
    }

    /** Strefa w danym miejscu (tylko overworld). Tunel metra liczy sie jako blokada. */
    public Zone at(Level level, BlockPos p) {
        if (level.dimension() != Level.OVERWORLD) {
            return null;
        }
        for (Zone z : zones) {
            if (z.contains(p)) {
                return z;
            }
        }
        if (inMetroTunnel(p)) {
            return new Zone("metro", "Tunel metra", 0, 0, 0, 0, 0, false);
        }
        return null;
    }

    private static boolean bypass(Player p) {
        return p != null && p.isCreative();
    }

    private void record(ServerLevel level, BlockPos pos, Zone z, boolean neighbours) {
        Data d = Data.get(level);
        long now = level.getGameTime();
        List<BlockPos> list = new ArrayList<>();
        list.add(pos.immutable());
        if (neighbours) {
            for (Direction dir : Direction.values()) {
                list.add(pos.relative(dir));
            }
            list.add(pos.above(2));
        }
        for (BlockPos p : list) {
            Entry e = d.pending.get(p);
            if (e == null) {
                e = new Entry();
                e.state = level.getBlockState(p);
                BlockEntity be = level.getBlockEntity(p);
                e.be = be == null ? null : be.saveWithFullMetadata(level.registryAccess());
                e.zone = z.id();
                d.pending.put(p, e);
            }
            e.changed = now;
        }
        d.setDirty();
    }

    private static void deny(Player p, Zone z) {
        if (p instanceof ServerPlayer sp) {
            sp.displayClientMessage(Component.literal("⛔ " + z.name() + " - tu nie można niszczyć ani budować").withStyle(ChatFormatting.RED), true);
        }
    }

    // ------------------------------------------------------------------ zdarzenia
    @SubscribeEvent(priority = EventPriority.LOW)
    public void onBreak(BlockEvent.BreakEvent event) {
        if (!(event.getLevel() instanceof ServerLevel level) || bypass(event.getPlayer()) || paused) {
            return;
        }
        Zone z = at(level, event.getPos());
        if (z == null) {
            return;
        }
        if (!z.repair()) {
            event.setCanceled(true);
            deny(event.getPlayer(), z);
        } else if (!event.isCanceled()) {
            record(level, event.getPos(), z, true);
        }
    }

    @SubscribeEvent(priority = EventPriority.LOW)
    public void onPlace(BlockEvent.EntityPlaceEvent event) {
        if (!(event.getLevel() instanceof ServerLevel level) || paused) {
            return;
        }
        Player p = event.getEntity() instanceof Player pl ? pl : null;
        if (bypass(p)) {
            return;
        }
        Zone z = at(level, event.getPos());
        if (z == null) {
            return;
        }
        if (!z.repair()) {
            event.setCanceled(true);
            deny(p, z);
        } else if (!event.isCanceled()) {
            Data d = Data.get(level);
            BlockPos pos = event.getPos().immutable();
            Entry e = d.pending.get(pos);
            if (e == null) {
                e = new Entry();
                e.state = event.getBlockSnapshot().getState();
                e.be = event.getBlockSnapshot().getTag();
                e.zone = z.id();
                d.pending.put(pos, e);
            }
            e.changed = level.getGameTime();
            d.setDirty();
        }
    }

    @SubscribeEvent
    public void onFluid(BlockEvent.FluidPlaceBlockEvent event) {
        if (event.getLevel() instanceof ServerLevel level && !paused) {
            Zone z = at(level, event.getPos());
            if (z != null && z.repair()) {
                record(level, event.getPos(), z, false);
            } else if (z != null) {
                event.setNewState(event.getOriginalState());
            }
        }
    }

    @SubscribeEvent
    public void onBucket(PlayerInteractEvent.RightClickBlock event) {
        if (!(event.getLevel() instanceof ServerLevel level) || bypass(event.getEntity()) || paused
                || !(event.getItemStack().getItem() instanceof BucketItem)) {
            return;
        }
        for (BlockPos p : new BlockPos[]{event.getPos(), event.getPos().relative(event.getFace() == null ? Direction.UP : event.getFace())}) {
            Zone z = at(level, p);
            if (z == null) {
                continue;
            }
            if (!z.repair()) {
                event.setCanceled(true);
                deny(event.getEntity(), z);
                return;
            }
            record(level, p, z, true);
        }
    }

    @SubscribeEvent
    public void onExplosion(ExplosionEvent.Detonate event) {
        if (!(event.getLevel() instanceof ServerLevel level) || paused) {
            return;
        }
        Iterator<BlockPos> it = event.getAffectedBlocks().iterator();
        while (it.hasNext()) {
            BlockPos p = it.next();
            Zone z = at(level, p);
            if (z == null) {
                continue;
            }
            if (!z.repair()) {
                it.remove();
            } else if (!level.getBlockState(p).isAir()) {
                record(level, p, z, true);
            }
        }
    }

    @SubscribeEvent
    public void onTick(ServerTickEvent.Post event) {
        MinecraftServer server = event.getServer();
        if (zones.isEmpty() || server.getTickCount() % 20 != 0) {
            return;
        }
        ServerLevel level = server.overworld();
        if (server.getTickCount() % 100 == 0) {
            repair(level, false);
        }
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {        // komunikat przy wejsciu do strefy
            Zone z = p.level() == level ? at(level, p.blockPosition()) : null;
            String id = z == null ? null : z.id();
            String was = where.get(p.getUUID());
            if (id != null && !id.equals(was)) {
                p.displayClientMessage(Component.literal((z.repair() ? "🛡 " : "🚇 ") + z.name() + (z.repair()
                        ? " - teren chroniony: zniszczenia same się naprawią, postawione bloki znikną"
                        : " - teren chroniony")).withStyle(ChatFormatting.AQUA), true);
            }
            if (id == null) {
                where.remove(p.getUUID());
            } else {
                where.put(p.getUUID(), id);
            }
        }
    }

    /** Przywraca oryginalne bloki. force = od razu, bez czekania i bez sprawdzania graczy. */
    public int repair(ServerLevel level, boolean force) {
        Data d = Data.get(level);
        if (d.pending.isEmpty()) {
            return 0;
        }
        long now = level.getGameTime();
        int done = 0;
        List<ServerPlayer> players = level.players();
        var graves = GraveData.get(level).graves;
        Iterator<Map.Entry<BlockPos, Entry>> it = d.pending.entrySet().iterator();
        while (it.hasNext() && (force || done < PER_TICK)) {
            Map.Entry<BlockPos, Entry> me = it.next();
            BlockPos pos = me.getKey();
            Entry e = me.getValue();
            if (graves.containsKey(pos.asLong())) {          // grob gracza ma pierwszenstwo przed naprawa
                it.remove();
                continue;
            }
            if (!force) {
                if (now - e.changed < DELAY || !level.isLoaded(pos)) {
                    continue;
                }
                boolean near = false;
                for (ServerPlayer p : players) {
                    if (p.blockPosition().distSqr(pos) < CLEAR * CLEAR) {
                        near = true;
                        break;
                    }
                }
                if (near) {
                    continue;
                }
            }
            if (!level.getBlockState(pos).equals(e.state) || e.be != null) {
                level.removeBlockEntity(pos);
                level.setBlock(pos, e.state, 2 | 16);
                if (e.be != null) {
                    BlockEntity be = level.getBlockEntity(pos);
                    if (be != null) {
                        be.loadWithComponents(e.be, level.registryAccess());
                        be.setChanged();
                    }
                }
            }
            it.remove();
            done++;
        }
        if (done > 0) {
            d.setDirty();
        }
        return done;
    }

    public int pendingCount(ServerLevel level) {
        return Data.get(level).pending.size();
    }

    @SubscribeEvent
    public void onCommands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("snowstrefa")
                .requires(s -> s.hasPermission(2))
                .then(Commands.literal("lista").executes(c -> {
                    for (Zone z : zones) {
                        c.getSource().sendSuccess(() -> Component.literal((z.repair() ? "🛡 " : "⛔ ") + z.name() + ": " + z.x() + " " + z.z()
                                + " r=" + z.r() + " y " + z.ymin() + ".." + z.ymax()), false);
                    }
                    int n = pendingCount(c.getSource().getServer().overworld());
                    c.getSource().sendSuccess(() -> Component.literal("Czeka na naprawę: " + n + " bloków" + (paused ? " (ochrona WSTRZYMANA)" : "")), false);
                    return 1;
                }))
                .then(Commands.literal("napraw").executes(c -> {
                    int n = repair(c.getSource().getServer().overworld(), true);
                    c.getSource().sendSuccess(() -> Component.literal("Naprawiono " + n + " bloków."), true);
                    return n;
                }))
                .then(Commands.literal("pauza").executes(c -> {
                    paused = !paused;
                    c.getSource().sendSuccess(() -> Component.literal(paused
                            ? "Ochrona stref WSTRZYMANA (zmiany zostaną na stałe)." : "Ochrona stref włączona."), true);
                    return 1;
                })));
    }
}
