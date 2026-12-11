package pl.snowsmp.metro;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.simibubi.create.Create;
import com.simibubi.create.content.contraptions.glue.SuperGlueEntity;
import com.simibubi.create.content.trains.bogey.AbstractBogeyBlock;
import com.simibubi.create.content.trains.entity.Train;
import com.simibubi.create.content.trains.schedule.Schedule;
import com.simibubi.create.content.trains.schedule.ScheduleEntry;
import com.simibubi.create.content.trains.schedule.condition.ScheduleWaitCondition;
import com.simibubi.create.content.trains.schedule.condition.ScheduledDelay;
import com.simibubi.create.content.trains.schedule.destination.DestinationInstruction;
import com.simibubi.create.content.trains.station.GlobalStation;
import com.simibubi.create.content.trains.station.StationBlockEntity;
import com.simibubi.create.content.trains.track.BezierConnection;
import com.simibubi.create.content.trains.track.TrackBlock;
import com.simibubi.create.content.trains.track.TrackBlockEntity;
import com.simibubi.create.content.trains.track.TrackMaterial;
import com.simibubi.create.content.trains.track.TrackShape;
import java.io.Reader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.createmod.catnip.data.Couple;
import net.minecraft.ChatFormatting;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.HolderLookup;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Metro SnowSMP na torach Create: petla wokol wyspy, 4 stacje, 2 pociagi w tym samym kierunku,
 * semafory na wyjazdach ze stacji (pociagi sie nie dogonia). Buduje sie samo przy pierwszym starcie swiata
 * albo /snowmetro buduj. Geometria z world/snowsmp_metro.json. /metro - informacja dla graczy.
 */
public class Metro {
    private static final Logger LOG = LoggerFactory.getLogger("SnowSMP/Metro");
    private static final UUID OWNER = UUID.fromString("5a0e5a0e-0000-4000-8000-00000000a1e7");
    /** nazwa pociagu -> indeks stacji startowej. */
    public static final String[] TRAINS = {"Ekspres Mikołaj", "Ekspres Renifer"};
    private static final int[] TRAIN_START = {0, 2};
    private static final String OLD_NAME = "Ekspres SnowSMP";
    private static final int VERSION = 2;
    private static final int LEN = 13;
    private static final int WAIT_S = 15;

    private record Stop(String name, BlockPos target, BlockPos block, BlockPos signal, Direction assembly, Direction travel, int[] entrance) {}

    private int phase = -1;
    private int timer;
    private int waits;
    private int my, hx, hz, r;
    private final List<Stop> stops = new ArrayList<>();
    private final List<Integer> assembling = new ArrayList<>();
    private final Set<ChunkPos> forced = new HashSet<>();
    private final Map<UUID, String> lastAt = new HashMap<>();
    private CommandSourceStack reporter;

    public static class Data extends SavedData {
        int version;

        static Data get(ServerLevel level) {
            return level.getDataStorage().computeIfAbsent(new SavedData.Factory<>(Data::new, Data::load, null), "snowsmp_metro");
        }

        static Data load(CompoundTag tag, HolderLookup.Provider reg) {
            Data d = new Data();
            d.version = tag.contains("version") ? tag.getInt("version") : (tag.getBoolean("built") ? 1 : 0);
            return d;
        }

        @Override
        public CompoundTag save(CompoundTag tag, HolderLookup.Provider reg) {
            tag.putInt("version", version);
            tag.putBoolean("built", version > 0);
            return tag;
        }
    }

    // ------------------------------------------------------------------ zdarzenia
    @SubscribeEvent
    public void onStarted(ServerStartedEvent event) {
        ServerLevel level = event.getServer().overworld();
        if (loadConfig(event.getServer()) && Data.get(level).version < VERSION) {
            start(event.getServer(), null);
        }
    }

    @SubscribeEvent
    public void onCommands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("snowmetro")
                .requires(s -> s.hasPermission(2))
                .then(Commands.literal("buduj").executes(c -> {
                    if (phase >= 0) {
                        c.getSource().sendFailure(Component.literal("Budowa juz trwa (faza " + phase + ")."));
                        return 0;
                    }
                    return start(c.getSource().getServer(), c.getSource()) ? 1 : 0;
                }))
                .then(Commands.literal("reset").executes(c -> {
                    if (phase >= 0) {
                        c.getSource().sendFailure(Component.literal("Budowa juz trwa (faza " + phase + ")."));
                        return 0;
                    }
                    int n = 0;
                    for (Train t : new ArrayList<>(Create.RAILWAYS.trains.values())) {
                        String nm = t.name == null ? "" : t.name.getString();
                        if (nm.equals(OLD_NAME) || java.util.Arrays.asList(TRAINS).contains(nm)) {
                            for (var car : t.carriages) {
                                var e = car.anyAvailableEntity();
                                if (e != null) {
                                    e.discard();
                                }
                            }
                            t.invalid = true;
                            n++;
                        }
                    }
                    int removed = n;
                    c.getSource().sendSuccess(() -> Component.literal("Usunieto pociagi: " + removed + ". Naprawiam tory i skladam od nowa..."), true);
                    if (!start(c.getSource().getServer(), c.getSource())) {
                        return 0;
                    }
                    timer = 60;
                    return 1;
                }))
                .then(Commands.literal("stan").executes(c -> status(c.getSource(), true))));
        event.getDispatcher().register(Commands.literal("metro").executes(c -> status(c.getSource(), false)));
    }

    @SubscribeEvent
    public void onTick(ServerTickEvent.Post event) {
        ServerLevel level = event.getServer().overworld();
        if (event.getServer().getTickCount() % 10 == 0) {
            announce(level);
        }
        if (phase < 0 || --timer > 0) {
            return;
        }
        try {
            step(level);
        } catch (Exception e) {
            LOG.error("Budowa metra przerwana w fazie {}", phase, e);
            say("Budowa metra przerwana: " + e);
            finish(level, false);
        }
    }

    // ------------------------------------------------------------------ konfiguracja
    private boolean loadConfig(MinecraftServer server) {
        Path file = server.getWorldPath(LevelResource.ROOT).resolve("snowsmp_metro.json");
        if (!Files.exists(file)) {
            return false;
        }
        JsonObject cfg;
        try (Reader rd = Files.newBufferedReader(file)) {
            cfg = JsonParser.parseReader(rd).getAsJsonObject();
        } catch (Exception e) {
            LOG.error("Zly snowsmp_metro.json", e);
            return false;
        }
        my = cfg.get("y").getAsInt();
        hx = cfg.get("x").getAsInt();
        hz = cfg.get("z").getAsInt();
        r = cfg.get("r").getAsInt();
        stops.clear();
        for (var el : cfg.getAsJsonArray("stacje")) {
            JsonArray a = el.getAsJsonArray();
            int x = a.get(0).getAsInt(), z = a.get(1).getAsInt();
            // jazda zgodnie z ruchem wskazowek zegara (x na wschod, z na poludnie)
            Direction travel = Math.abs(z) == hz ? (z < 0 ? Direction.EAST : Direction.WEST)
                    : (x > 0 ? Direction.SOUTH : Direction.NORTH);
            BlockPos target = new BlockPos(x, my, z);
            BlockPos block = target.relative(travel.getClockWise(), 2);
            BlockPos signal = target.relative(travel, 4).relative(travel.getCounterClockWise(), 2);
            int[] entrance = a.size() > 3 ? new int[]{a.get(3).getAsJsonArray().get(0).getAsInt(), a.get(3).getAsJsonArray().get(1).getAsInt()} : new int[]{x, z};
            stops.add(new Stop(a.get(2).getAsString(), target, block, signal, travel.getOpposite(), travel, entrance));
        }
        return !stops.isEmpty();
    }

    // ------------------------------------------------------------------ budowa
    private boolean start(MinecraftServer server, CommandSourceStack src) {
        reporter = src;
        if (!loadConfig(server)) {
            say("Brak world/snowsmp_metro.json - swiat nie jest z generatora SnowSMP.");
            return false;
        }
        phase = 0;
        timer = 1;
        waits = 0;
        say("Buduje metro: " + stops.size() + " stacje, " + TRAINS.length + " pociagi, petla " + (2 * hx) + "x" + (2 * hz) + ".");
        return true;
    }

    private void step(ServerLevel level) {
        switch (phase) {
            case 0 -> {
                forceLoop(level, true);
                layTracks(level);
                phase = 1;
                timer = 80;
            }
            case 1 -> {
                for (Stop s : stops) {
                    placeTargeting(level, "create:track_station", s.block(), s.target(), s.assembly());
                    placeTargeting(level, "create:track_signal", s.signal(), s.target().relative(s.travel(), 4), s.assembly());
                }
                phase = 2;
                timer = 40;
            }
            case 2 -> {
                int ok = 0;
                for (Stop s : stops) {
                    if (level.getBlockEntity(s.block()) instanceof StationBlockEntity be && be.getStation() != null) {
                        be.updateName(s.name());
                        Direction d = be.getAssemblyDirection();
                        if (d != s.assembly()) {
                            throw new IllegalStateException("stacja " + s.name() + " patrzy w " + d + " zamiast " + s.assembly());
                        }
                        ok++;
                    }
                }
                if (ok < stops.size()) {
                    if (++waits > 15) {
                        throw new IllegalStateException("stacje bez grafu torow: " + ok + "/" + stops.size());
                    }
                    timer = 20;
                    return;
                }
                Train old = findTrain(OLD_NAME);
                if (old != null) {
                    old.name = Component.literal(TRAINS[0]);
                }
                assembling.clear();
                for (int i = 0; i < TRAINS.length; i++) {
                    if (findTrain(TRAINS[i]) != null) {
                        continue;
                    }
                    Stop s = stops.get(TRAIN_START[i] % stops.size());
                    StationBlockEntity be = (StationBlockEntity) level.getBlockEntity(s.block());
                    if (be.getStation().getPresentTrain() != null || trainNear(s.target())) {
                        say("Stacja " + s.name() + " zajeta - " + TRAINS[i] + " nie zlozony, sprobuj /snowmetro buduj pozniej.");
                        continue;
                    }
                    buildTrain(level, s);
                    be.enterAssemblyMode(null);
                    assembling.add(i);
                }
                phase = 3;
                timer = 20;
            }
            case 3 -> {
                for (int i : assembling) {
                    Stop s = stops.get(TRAIN_START[i] % stops.size());
                    StationBlockEntity be = (StationBlockEntity) level.getBlockEntity(s.block());
                    be.assemble(OWNER);
                    GlobalStation st = be.getStation();
                    Train train = st == null ? null : st.getPresentTrain();
                    if (train == null) {
                        throw new IllegalStateException("skladanie " + TRAINS[i] + " nie wyszlo (zobacz log Create)");
                    }
                    be.exitAssemblyMode();
                    train.name = Component.literal(TRAINS[i]);
                }
                phase = 4;
                timer = 20;
            }
            case 4 -> {
                for (int i = 0; i < TRAINS.length; i++) {
                    Train train = findTrain(TRAINS[i]);
                    if (train != null) {
                        train.runtime.setSchedule(schedule(TRAIN_START[i]), true);
                    }
                }
                say("Metro gotowe: " + countTrains() + " pociagi jezdza po " + stops.size() + " stacjach.");
                finish(level, true);
            }
            default -> phase = -1;
        }
    }

    private boolean trainNear(BlockPos p) {
        for (Train t : Create.RAILWAYS.trains.values()) {
            for (var c : t.carriages) {
                var e = c.anyAvailableEntity();
                if (e != null && e.blockPosition().distSqr(p) < 20 * 20) {
                    return true;
                }
            }
        }
        return false;
    }

    private void finish(ServerLevel level, boolean ok) {
        if (ok) {
            Data d = Data.get(level);
            d.version = VERSION;
            d.setDirty();
        }
        forceLoop(level, false);
        phase = -1;
    }

    private void forceLoop(ServerLevel level, boolean on) {
        if (on) {
            for (int x = -hx; x <= hx; x += 8) {
                forced.add(new ChunkPos(new BlockPos(x, my, -hz)));
                forced.add(new ChunkPos(new BlockPos(x, my, hz)));
            }
            for (int z = -hz; z <= hz; z += 8) {
                forced.add(new ChunkPos(new BlockPos(-hx, my, z)));
                forced.add(new ChunkPos(new BlockPos(hx, my, z)));
            }
            for (ChunkPos c : forced) {
                level.setChunkForced(c.x, c.z, true);
            }
        } else {
            for (ChunkPos c : forced) {
                level.setChunkForced(c.x, c.z, false);
            }
            forced.clear();
        }
    }

    private static BlockState track(TrackShape shape, boolean turn) {
        return TrackMaterial.ANDESITE.getBlock().defaultBlockState()
                .setValue(TrackBlock.SHAPE, shape).setValue(TrackBlock.HAS_BE, turn);
    }

    private void setIfDifferent(ServerLevel level, BlockPos p, BlockState s) {
        if (!level.getBlockState(p).equals(s)) {
            level.setBlock(p, s, 3);
        }
    }

    private void layTracks(ServerLevel level) {
        for (int x = -hx + r; x <= hx - r; x++) {
            for (int z : new int[]{-hz, hz}) {
                setIfDifferent(level, new BlockPos(x, my, z), track(TrackShape.XO, Math.abs(x) == hx - r));
            }
        }
        for (int z = -hz + r; z <= hz - r; z++) {
            for (int x : new int[]{-hx, hx}) {
                setIfDifferent(level, new BlockPos(x, my, z), track(TrackShape.ZO, Math.abs(z) == hz - r));
            }
        }
        Vec3 up = new Vec3(0, 1, 0);
        for (int sx : new int[]{-1, 1}) {
            for (int sz : new int[]{-1, 1}) {
                int cx = sx * hx, cz = sz * hz, ix = -sx, iz = -sz;
                BlockPos p1 = new BlockPos(cx + ix * r, my, cz);
                BlockPos p2 = new BlockPos(cx, my, cz + iz * r);
                Vec3 a1 = new Vec3(-ix, 0, 0), a2 = new Vec3(0, 0, -iz);
                Vec3 s1 = new Vec3(p1.getX() + 0.5 + a1.x * 0.5, my, p1.getZ() + 0.5);
                Vec3 s2 = new Vec3(p2.getX() + 0.5, my, p2.getZ() + 0.5 + a2.z * 0.5);
                BezierConnection bc = new BezierConnection(Couple.create(p1, p2), Couple.create(s1, s2), Couple.create(a1, a2),
                        Couple.create(up, up), true, false, TrackMaterial.ANDESITE);
                if (level.getBlockEntity(p1) instanceof TrackBlockEntity t1 && level.getBlockEntity(p2) instanceof TrackBlockEntity t2) {
                    if (!t1.getConnections().containsKey(p2)) {
                        t1.addConnection(bc);
                        t2.addConnection(bc.secondary());
                    }
                } else {
                    throw new IllegalStateException("brak koncowek luku przy " + p1 + " / " + p2);
                }
            }
        }
    }

    /** Stacja albo semafor: blok obok toru, cel ustawiony przez NBT zachowania TrackTargeting. */
    private void placeTargeting(ServerLevel level, String id, BlockPos pos, BlockPos target, Direction dir) {
        Block b = block(id);
        if (!level.getBlockState(pos).is(b)) {
            level.setBlock(pos, b.defaultBlockState(), 3);
        }
        BlockEntity be = level.getBlockEntity(pos);
        CompoundTag tag = be.saveWithoutMetadata(level.registryAccess());
        tag.put("TargetTrack", NbtUtils.writeBlockPos(target.subtract(pos)));
        tag.putBoolean("TargetDirection", dir.getAxisDirection() == Direction.AxisDirection.POSITIVE);
        be.loadWithComponents(tag, level.registryAccess());
        be.setChanged();
    }

    // ------------------------------------------------------------------ pociag
    private static Block block(String id) {
        return BuiltInRegistries.BLOCK.get(ResourceLocation.parse(id));
    }

    @SuppressWarnings({"unchecked", "rawtypes"})
    private static BlockState with(BlockState s, String prop, String value) {
        Property p = s.getBlock().getStateDefinition().getProperty(prop);
        return p == null ? s : s.setValue(p, (Comparable) p.getValue(value).orElseThrow());
    }

    /** Wagon 13x5x5: kabina z nastawnia i plomykiem (konduktor), siedzenia, okna, 4 wejscia, dach z lampami. */
    private void buildTrain(ServerLevel level, Stop s) {
        Direction fwd = s.assembly();
        Direction side = fwd.getClockWise();
        BlockPos origin = s.target();
        BlockState red = Blocks.RED_CONCRETE.defaultBlockState();
        BlockState white = Blocks.WHITE_CONCRETE.defaultBlockState();
        BlockState glass = Blocks.GLASS.defaultBlockState();
        BlockState floor = Blocks.POLISHED_DEEPSLATE.defaultBlockState();
        BlockState air = Blocks.AIR.defaultBlockState();
        BlockState seat = block("create:red_seat").defaultBlockState();
        BlockState bogey = block("create:small_bogey").defaultBlockState().setValue(AbstractBogeyBlock.AXIS, fwd.getAxis());
        BlockState controls = with(block("create:controls").defaultBlockState(), "facing", fwd.getSerializedName());
        BlockState blaze = with(block("create:blaze_burner").defaultBlockState(), "blaze", "smouldering");
        blaze = with(blaze, "facing", fwd.getOpposite().getSerializedName());
        AABB box = null;
        for (int t = 0; t < LEN; t++) {
            for (int l = -2; l <= 2; l++) {
                for (int dy = 1; dy <= 5; dy++) {
                    BlockPos p = origin.relative(fwd, t + 1).relative(side, l).above(dy);
                    boolean wall = Math.abs(l) == 2, end = t == 0 || t == LEN - 1;
                    boolean doorT = t == 3 || t == 4 || t == 8 || t == 9;
                    BlockState b = air;
                    if (dy == 1) {
                        b = l == 0 && (t == 0 || t == 9) ? bogey : floor;
                    } else if (dy == 5) {
                        b = l == 0 && (t == 3 || t == 6 || t == 9) ? Blocks.SEA_LANTERN.defaultBlockState() : white;
                    } else if (wall) {
                        b = doorT ? (dy == 4 ? red : air) : (dy == 3 && !end ? glass : red);
                    } else if (end) {
                        b = dy == 3 ? glass : dy == 4 ? red : (t == 0 && l == 0 ? controls : red);
                    } else if (dy == 2) {
                        if (t == 1 && l == 0) {
                            b = blaze;
                        } else if (l != 0 && t >= 2 && !doorT) {
                            b = seat;
                        }
                    }
                    level.setBlock(p, b, 3);
                    AABB cell = new AABB(p);
                    box = box == null ? cell : box.minmax(cell);
                }
            }
        }
        level.addFreshEntity(new SuperGlueEntity(level, box));
    }

    private Schedule schedule(int startIdx) {
        Schedule sch = new Schedule();
        sch.cyclic = true;
        for (int k = 0; k < stops.size(); k++) {
            Stop s = stops.get((startIdx + k) % stops.size());
            DestinationInstruction go = new DestinationInstruction();
            go.getData().putString("Text", s.name());
            ScheduledDelay wait = new ScheduledDelay();
            wait.getData().putInt("Value", WAIT_S);
            List<ScheduleWaitCondition> one = new ArrayList<>();
            one.add(wait);
            List<List<ScheduleWaitCondition>> cond = new ArrayList<>();
            cond.add(one);
            sch.entries.add(new ScheduleEntry(go, cond));
        }
        return sch;
    }

    private static Train findTrain(String name) {
        for (Train t : Create.RAILWAYS.trains.values()) {
            if (t.name != null && name.equals(t.name.getString())) {
                return t;
            }
        }
        return null;
    }

    private static int countTrains() {
        int n = 0;
        for (String s : TRAINS) {
            if (findTrain(s) != null) {
                n++;
            }
        }
        return n;
    }

    private String nextAfter(String station) {
        for (int i = 0; i < stops.size(); i++) {
            if (stops.get(i).name().equals(station)) {
                return stops.get((i + 1) % stops.size()).name();
            }
        }
        return "?";
    }

    // ------------------------------------------------------------------ informacja dla graczy
    private void announce(ServerLevel level) {
        if (stops.isEmpty()) {
            return;
        }
        for (String name : TRAINS) {
            Train t = findTrain(name);
            if (t == null) {
                continue;
            }
            GlobalStation at = t.getCurrentStation();
            watchdog(level, t, at);
            String now = at == null ? null : at.name;
            String was = lastAt.put(t.id, now);
            if (now == null || now.equals(was)) {
                continue;
            }
            for (Stop s : stops) {
                if (!s.name().equals(now)) {
                    continue;
                }
                Component msg = Component.literal("🚇 " + name + " na stacji " + now).withStyle(ChatFormatting.AQUA)
                        .append(Component.literal(" - następna: " + nextAfter(now) + ", odjazd za " + WAIT_S + " s").withStyle(ChatFormatting.GRAY));
                for (ServerPlayer p : level.players()) {
                    if (p.blockPosition().distSqr(s.target()) < 40 * 40) {
                        p.displayClientMessage(msg, true);
                    }
                }
                level.playSound(null, s.target().above(3), SoundEvents.NOTE_BLOCK_CHIME.value(), SoundSource.BLOCKS, 1.5f, 1.2f);
            }
        }
    }

    private final Map<UUID, String> lastSig = new HashMap<>();
    private final Map<UUID, Long> lastChange = new HashMap<>();
    private static final long STUCK_TICKS = 20L * 120;

    /** Pociag, ktory 2 min nie zmienil stanu (postoj trwa 15 s), dostaje rozklad od nowa od nastepnej stacji. */
    private void watchdog(ServerLevel level, Train t, GlobalStation at) {
        long now = level.getGameTime();
        GlobalStation dest = t.navigation.destination;
        String sig = t.runtime.state + "|" + t.runtime.currentEntry + "|" + (at == null ? "-" : at.name) + "|" + (dest == null ? "-" : dest.name);
        if (Math.abs(t.speed) > 0.01 || !sig.equals(lastSig.put(t.id, sig)) || !lastChange.containsKey(t.id)) {
            lastChange.put(t.id, now);
            return;
        }
        if (t.derailed || now - lastChange.get(t.id) < STUCK_TICKS) {
            return;
        }
        int start = 0;
        for (int i = 0; i < stops.size(); i++) {
            if (at != null && stops.get(i).name().equals(at.name)) {
                start = (i + 1) % stops.size();
            } else if (at == null && dest != null && stops.get(i).name().equals(dest.name)) {
                start = i;
            }
        }
        t.runtime.setSchedule(schedule(start), true);
        lastChange.put(t.id, now);
        LOG.warn("Metro: pociag {} stal {} s bez zmian ({}), rozklad odswiezony od stacji {}",
                t.name.getString(), STUCK_TICKS / 20, sig, stops.get(start).name());
    }

    private int status(CommandSourceStack src, boolean admin) {
        if (admin && phase >= 0) {
            src.sendSuccess(() -> Component.literal("Budowa w toku, faza " + phase), false);
        }
        src.sendSuccess(() -> Component.literal("❄ Metro SnowSMP ❄").withStyle(ChatFormatting.AQUA, ChatFormatting.BOLD), false);
        int n = 0;
        for (Train t : Create.RAILWAYS.trains.values()) {
            n++;
            GlobalStation at = t.getCurrentStation();
            GlobalStation dest = t.navigation.destination;
            String where = at != null ? "stoi na stacji " + at.name + " (dalej: " + nextAfter(at.name) + ")"
                    : dest != null ? "jedzie do: " + dest.name : "czeka";
            String line = " 🚆 " + t.name.getString() + ": " + where
                    + (admin ? String.format(" [%.2f b/t%s%s%s%s%s, stan %s]", t.speed, t.derailed ? ", WYKOLEJONY" : "",
                            t.runtime.paused ? ", PAUZA" : "", t.runtime.getSchedule() == null ? ", BEZ ROZKLADU" : ", wpis " + t.runtime.currentEntry,
                            t.hasForwardConductor() ? "" : ", BRAK KONDUKTORA", t.navigation.waitingForSignal != null ? ", czeka na semafor" : "", t.runtime.state) : "");
            src.sendSuccess(() -> Component.literal(line).withStyle(ChatFormatting.WHITE), false);
        }
        if (n == 0) {
            src.sendSuccess(() -> Component.literal(" Brak pociągów.").withStyle(ChatFormatting.GRAY), false);
        }
        StringBuilder sb = new StringBuilder(" Stacje (wejścia): ");
        for (int i = 0; i < stops.size(); i++) {
            Stop s = stops.get(i);
            sb.append(s.name()).append(" ").append(s.entrance()[0]).append(" ").append(s.entrance()[1]);
            if (i < stops.size() - 1) {
                sb.append(" → ");
            }
        }
        String st = sb.toString();
        src.sendSuccess(() -> Component.literal(st).withStyle(ChatFormatting.GRAY), false);
        src.sendSuccess(() -> Component.literal(" Pętla dookoła wyspy, pociąg co ok. 1,5 min, postój " + WAIT_S + " s.").withStyle(ChatFormatting.DARK_GRAY), false);
        return 1;
    }

    private void say(String msg) {
        LOG.info(msg);
        if (reporter != null) {
            reporter.sendSuccess(() -> Component.literal(msg), true);
        }
    }
}
