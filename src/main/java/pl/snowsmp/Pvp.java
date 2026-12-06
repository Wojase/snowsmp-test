package pl.snowsmp;

import java.time.*;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.Level;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

public class Pvp {
    private static final ZoneId ZONE = ZoneId.of("Europe/Warsaw");
    private static final int ARENA_X = -170, ARENA_Z = 200, ARENA_R = 30;

    private Boolean forced; // ustawiane komenda; null = wedlug godzin
    private boolean wasActive;
    private boolean warned;

    /** Piatek i sobota 20:00-21:00. */
    static boolean scheduled(ZonedDateTime t) {
        DayOfWeek d = t.getDayOfWeek();
        return (d == DayOfWeek.FRIDAY || d == DayOfWeek.SATURDAY) && t.getHour() == 20;
    }

    public boolean active() {
        return forced != null ? forced : scheduled(ZonedDateTime.now(ZONE));
    }

    /** Czy a moze zranic v (bronie obszarowe, pociski). */
    public boolean allowed(net.minecraft.world.entity.player.Player a, net.minecraft.world.entity.player.Player v) {
        return active() || (a instanceof ServerPlayer sa && v instanceof ServerPlayer sv && inArena(sa) && inArena(sv));
    }

    private static boolean inArena(ServerPlayer p) {
        double dx = p.getX() - ARENA_X, dz = p.getZ() - ARENA_Z;
        return p.level().dimension() == Level.OVERWORLD && dx * dx + dz * dz <= ARENA_R * ARENA_R;
    }

    @SubscribeEvent
    public void onDamage(LivingIncomingDamageEvent event) {
        if (event.getEntity() instanceof ServerPlayer victim
                && event.getSource().getEntity() instanceof ServerPlayer attacker
                && victim != attacker
                && !active() && !(inArena(victim) && inArena(attacker))) {
            event.setCanceled(true);
        }
    }

    @SubscribeEvent
    public void onTick(ServerTickEvent.Post event) {
        MinecraftServer server = event.getServer();
        if (server.getTickCount() % 20 != 0) return;
        boolean soon = scheduled(ZonedDateTime.now(ZONE).plusMinutes(10));
        boolean now = active();
        if (soon && !now && !warned) say(server, "PvP wlaczy sie za 10 minut!");
        warned = soon;
        if (now != wasActive) say(server, now ? "PvP WLACZONE!" : "PvP wylaczone.");
        wasActive = now;
    }

    private static void say(MinecraftServer server, String text) {
        server.getPlayerList().broadcastSystemMessage(Component.literal("[SnowSMP] " + text), false);
    }

    @SubscribeEvent
    public void onCommands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("snowpvp")
                .requires(s -> s.hasPermission(2))
                .then(Commands.literal("on").executes(c -> { forced = true; return 1; }))
                .then(Commands.literal("off").executes(c -> { forced = false; return 1; }))
                .then(Commands.literal("auto").executes(c -> { forced = null; return 1; })));
    }
}
