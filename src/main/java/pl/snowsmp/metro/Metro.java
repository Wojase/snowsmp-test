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
import java.util.HashSet;
import java.util.List;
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
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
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
 * Metro SnowSMP na torach Create: petla wokol wyspy, 4 stacje, jeden pociag z rozkladem.
 * Buduje sie samo przy pierwszym starcie swiata (albo /snowmetro buduj). Geometria z world/snowsmp_metro.json.
 */
public class Metro {
    private static final Logger LOG = LoggerFactory.getLogger("SnowSMP/Metro");
    private static final UUID OWNER = UUID.fromString("5a0e5a0e-0000-4000-8000-00000000a1e7");
    public static final String TRAIN_NAME = "Ekspres SnowSMP";
    private static final int LEN = 13;

    private record Stop(String name, BlockPos target, BlockPos block, Direction assembly) {}

    private int phase = -1;
    private int timer;
    private int waits;
    private int my, hx, hz, r;
    private final List<Stop> stops = new ArrayList<>();
    private final Set<ChunkPos> forced = new HashSet<>();
    private CommandSourceStack reporter;

    public static class Data extends SavedData {
        boolean built;

        static Data get(ServerLevel level) {
            return level.getDataStorage().computeIfAbsent(new SavedData.Factory<>(Data::new, Data::load, null), "snowsmp_metro");
        }

        static Data load(CompoundTag tag, HolderLookup.Provider reg) {
            Data d = new Data();
            d.built = tag.getBoolean("built");
            return d;
        }

        @Override
        public CompoundTag save(CompoundTag tag, HolderLookup.Provider reg) {
            tag.putBoolean("built", built);
            return tag;
        }
    }

    // ------------------------------------------------------------------ zdarzenia
    @SubscribeEvent
    public void onStarted(ServerStartedEvent event) {
        ServerLevel level = event.getServer().overworld();
        if (!Data.get(level).built && config(event.getServer()) != null) {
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
                .then(Commands.literal("stan").executes(c -> status(c.getSource()))));
    }

    @SubscribeEvent
    public void onTick(ServerTickEvent.Post event) {
        if (phase < 0) {
            return;
        }
        ServerLevel level = event.getServer().overworld();
        if (--timer > 0) {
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

    // ------------------------------------------------------------------ budowa
    private static JsonObject config(MinecraftServer server) {
        Path file = server.getWorldPath(LevelResource.ROOT).resolve("snowsmp_metro.json");
        if (!Files.exists(file)) {
            return null;
        }
        try (Reader rd = Files.newBufferedReader(file)) {
            return JsonParser.parseReader(rd).getAsJsonObject();
        } catch (Exception e) {
            LOG.error("Zly snowsmp_metro.json", e);
            return null;
        }
    }

    private boolean start(MinecraftServer server, CommandSourceStack src) {
        JsonObject cfg = config(server);
        reporter = src;
        if (cfg == null) {
            say("Brak world/snowsmp_metro.json - swiat nie jest z generatora SnowSMP.");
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
            stops.add(new Stop(a.get(2).getAsString(), target, block, travel.getOpposite()));
        }
        phase = 0;
        timer = 1;
        waits = 0;
        say("Buduje metro: " + stops.size() + " stacje, petla " + (2 * hx) + "x" + (2 * hz) + ".");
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
                    placeStation(level, s);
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
                if (findTrain() != null) {
                    say("Pociag juz jezdzi - pomijam skladanie.");
                    finish(level, true);
                    return;
                }
                buildTrain(level, stops.get(0));
                StationBlockEntity be = (StationBlockEntity) level.getBlockEntity(stops.get(0).block());
                be.enterAssemblyMode(null);
                phase = 3;
                timer = 20;
            }
            case 3 -> {
                StationBlockEntity be = (StationBlockEntity) level.getBlockEntity(stops.get(0).block());
                be.assemble(OWNER);
                GlobalStation st = be.getStation();
                Train train = st == null ? null : st.getPresentTrain();
                if (train == null) {
                    throw new IllegalStateException("skladanie pociagu nie wyszlo (zobacz log Create)");
                }
                be.exitAssemblyMode();
                train.name = Component.literal(TRAIN_NAME);
                phase = 4;
                timer = 20;
            }
            case 4 -> {
                Train train = findTrain();
                if (train == null) {
                    throw new IllegalStateException("pociag zniknal po zlozeniu");
                }
                train.runtime.setSchedule(schedule(), true);
                say("Metro gotowe: " + TRAIN_NAME + " jezdzi po " + stops.size() + " stacjach.");
                finish(level, true);
            }
            default -> phase = -1;
        }
    }

    private void finish(ServerLevel level, boolean ok) {
        if (ok) {
            Data d = Data.get(level);
            d.built = true;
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

    private void layTracks(ServerLevel level) {
        for (int x = -hx + r; x <= hx - r; x++) {
            for (int z : new int[]{-hz, hz}) {
                level.setBlock(new BlockPos(x, my, z), track(TrackShape.XO, Math.abs(x) == hx - r), 3);
            }
        }
        for (int z = -hz + r; z <= hz - r; z++) {
            for (int x : new int[]{-hx, hx}) {
                level.setBlock(new BlockPos(x, my, z), track(TrackShape.ZO, Math.abs(z) == hz - r), 3);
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
                    t1.addConnection(bc);
                    t2.addConnection(bc.secondary());
                } else {
                    throw new IllegalStateException("brak koncowek luku przy " + p1 + " / " + p2);
                }
            }
        }
    }

    private void placeStation(ServerLevel level, Stop s) {
        level.setBlock(s.block(), block("create:track_station").defaultBlockState(), 3);
        StationBlockEntity be = (StationBlockEntity) level.getBlockEntity(s.block());
        CompoundTag tag = be.saveWithoutMetadata(level.registryAccess());
        tag.put("TargetTrack", NbtUtils.writeBlockPos(s.target().subtract(s.block())));
        tag.putBoolean("TargetDirection", s.assembly().getAxisDirection() == Direction.AxisDirection.POSITIVE);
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

    private Schedule schedule() {
        Schedule sch = new Schedule();
        sch.cyclic = true;
        for (Stop s : stops) {
            DestinationInstruction go = new DestinationInstruction();
            go.getData().putString("Text", s.name());
            ScheduledDelay wait = new ScheduledDelay();
            wait.getData().putInt("Value", 15);
            List<ScheduleWaitCondition> one = new ArrayList<>();
            one.add(wait);
            List<List<ScheduleWaitCondition>> cond = new ArrayList<>();
            cond.add(one);
            sch.entries.add(new ScheduleEntry(go, cond));
        }
        return sch;
    }

    private static Train findTrain() {
        for (Train t : Create.RAILWAYS.trains.values()) {
            if (t.name != null && TRAIN_NAME.equals(t.name.getString())) {
                return t;
            }
        }
        return null;
    }

    private int status(CommandSourceStack src) {
        if (phase >= 0) {
            src.sendSuccess(() -> Component.literal("Budowa w toku, faza " + phase), false);
        }
        int n = 0;
        for (Train t : Create.RAILWAYS.trains.values()) {
            n++;
            GlobalStation at = t.getCurrentStation();
            GlobalStation dest = t.navigation.destination;
            String line = t.name.getString() + ": " + String.format("%.2f", t.speed) + " b/t"
                    + (at != null ? ", stoi na: " + at.name : "") + (dest != null ? ", jedzie do: " + dest.name : "")
                    + (t.derailed ? ", WYKOLEJONY" : "");
            src.sendSuccess(() -> Component.literal(line).withStyle(ChatFormatting.AQUA), false);
        }
        if (n == 0) {
            src.sendSuccess(() -> Component.literal("Brak pociagow."), false);
        }
        return 1;
    }

    private void say(String msg) {
        LOG.info(msg);
        if (reporter != null) {
            reporter.sendSuccess(() -> Component.literal(msg), true);
        }
    }
}
