package pl.snowsmp;

import com.google.gson.JsonArray;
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
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundSetTitleTextPacket;
import net.minecraft.network.protocol.game.ClientboundSetTitlesAnimationPacket;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.AABB;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** Oltarze: prawy klik na lodestone przy arenie budzi bossa (odliczanie, odnowienie 20 min). */
public class Altars {
    public static final long COOLDOWN_TICKS = 20L * 60 * 20;
    private static final String[] TITLES = {"3", "2", "1"};

    private record Pending(String boss, BlockPos pos, long start, String who) {}

    private final List<Pending> pending = new ArrayList<>();
    private JsonObject arenas;

    public static class Data extends SavedData {
        final Map<String, Long> next = new HashMap<>();

        static Data get(ServerLevel level) {
            return level.getDataStorage().computeIfAbsent(new SavedData.Factory<>(Data::new, Data::load, null), "snowsmp_altars");
        }

        static Data load(CompoundTag tag, HolderLookup.Provider reg) {
            Data d = new Data();
            for (String k : tag.getAllKeys()) {
                d.next.put(k, tag.getLong(k));
            }
            return d;
        }

        @Override
        public CompoundTag save(CompoundTag tag, HolderLookup.Provider reg) {
            next.forEach(tag::putLong);
            return tag;
        }
    }

    private JsonObject arenas(MinecraftServer server) {
        if (arenas == null) {
            Path file = server.getWorldPath(LevelResource.ROOT).resolve("snowsmp_lochy.json");
            try (Reader r = Files.newBufferedReader(file)) {
                arenas = JsonParser.parseReader(r).getAsJsonObject();
            } catch (Exception e) {
                arenas = new JsonObject();
            }
        }
        return arenas;
    }

    @SubscribeEvent
    public void onUse(PlayerInteractEvent.RightClickBlock event) {
        if (!(event.getLevel() instanceof ServerLevel level) || !(event.getEntity() instanceof ServerPlayer player)) {
            return;
        }
        BlockPos pos = event.getPos();
        if (!level.getBlockState(pos).is(Blocks.LODESTONE) || level != level.getServer().overworld()) {
            return;
        }
        JsonObject all = arenas(level.getServer());
        for (String boss : all.keySet()) {
            JsonArray p = all.getAsJsonArray(boss);
            int ax = p.get(0).getAsInt(), az = p.get(1).getAsInt(), ay = p.get(2).getAsInt();
            if (Math.abs(pos.getX() - ax) > 8 || Math.abs(pos.getZ() - az) > 8 || Math.abs(pos.getY() - ay) > 8) {
                continue;
            }
            event.setCanceled(true);
            if (event.getHand() != net.minecraft.world.InteractionHand.MAIN_HAND) {
                return;
            }
            Data data = Data.get(level);
            long now = level.getGameTime();
            long next = data.next.getOrDefault(boss, 0L);
            if (now < next) {
                long min = (next - now) / 1200 + 1;
                player.sendSystemMessage(Component.literal("Ołtarz jeszcze odpoczywa: " + min + " min.").withStyle(ChatFormatting.GRAY));
                return;
            }
            AABB area = new AABB(ax - 80, ay - 40, az - 80, ax + 80, ay + 60, az + 80);
            boolean alive = !level.getEntitiesOfClass(Mob.class, area,
                    m -> m.isAlive() && (m instanceof pl.snowsmp.boss.SnowBoss || m instanceof pl.snowsmp.boss.RebelSnowman)).isEmpty();
            if (alive || pending.stream().anyMatch(q -> q.boss().equals(boss))) {
                player.sendSystemMessage(Component.literal("Boss już tu jest!").withStyle(ChatFormatting.RED));
                return;
            }
            data.next.put(boss, now + COOLDOWN_TICKS);
            data.setDirty();
            pending.add(new Pending(boss, new BlockPos(ax, ay, az), now, player.getName().getString()));
            level.playSound(null, pos, SoundEvents.BELL_RESONATE, SoundSource.HOSTILE, 2.0f, 0.8f);
            return;
        }
    }

    @SubscribeEvent
    public void onTick(ServerTickEvent.Post event) {
        if (pending.isEmpty()) {
            return;
        }
        ServerLevel level = event.getServer().overworld();
        long now = level.getGameTime();
        Iterator<Pending> it = pending.iterator();
        while (it.hasNext()) {
            Pending q = it.next();
            long t = now - q.start();
            List<ServerPlayer> near = level.getPlayers(pl -> pl.blockPosition().closerThan(q.pos(), 64));
            if (t % 20 == 0 && t / 20 < TITLES.length) {
                for (ServerPlayer pl : near) {
                    pl.connection.send(new ClientboundSetTitlesAnimationPacket(0, 20, 5));
                    pl.connection.send(new ClientboundSetTitleTextPacket(
                            Component.literal(TITLES[(int) (t / 20)]).withStyle(ChatFormatting.RED, ChatFormatting.BOLD)));
                }
                level.playSound(null, q.pos(), SoundEvents.NOTE_BLOCK_BASEDRUM.value(), SoundSource.HOSTILE, 2.0f, 0.6f);
            }
            if (t >= 20L * TITLES.length) {
                it.remove();
                Mob mob = Bosses.create(q.boss(), level);
                if (mob != null) {
                    mob.moveTo(q.pos().getX() + 0.5, q.pos().getY() + 3, q.pos().getZ() + 0.5, 0f, 0f);
                    level.addFreshEntity(mob);
                    level.getServer().getPlayerList().broadcastSystemMessage(Component.literal("❄ " + q.who() + " obudził bossa: ")
                            .withStyle(ChatFormatting.AQUA).append(mob.getDisplayName().copy().withStyle(ChatFormatting.GOLD, ChatFormatting.BOLD)), false);
                }
            }
        }
    }
}